"""Validate and convert one-point 2025 ERA5 hourly time-series NetCDF ZIP to UTC CSV.

Requires: numpy, pandas, h5py.
Usage:
    python era5_convert_and_audit.py /path/to/copernicus.zip \
        --out extension_v3/data/era5_marylebone_hourly_valid_time.csv

Does not alter the ZIP or any existing project code/data. Refuses to overwrite outputs.

IMPORTANT: valid_time is the *ending time* for hourly accumulated total
precipitation and solar radiation. Instantaneous fields are ERA5 valid-time
estimates, NOT operational forecasts. This script does not add forecast-time
shifts or join to AURN data. That is a separate, auditable modeling step.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import h5py
import numpy as np
import pandas as pd

EXPECTED_UNITS = {
    't2m':'K','d2m':'K','u10':'m s**-1','v10':'m s**-1',
    'sp':'Pa','tp':'m','ssrd':'J m**-2','blh':'m'
}


def decode_attr(x):
    if isinstance(x, bytes):return x.decode('utf-8')
    if hasattr(x, 'item') and getattr(x, 'ndim', None) == 0:
        return decode_attr(x.item())
    return str(x)


def sha_file(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1_048_576),b''):
            h.update(block)
    return h.hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('zipfile',type=Path)
    ap.add_argument('--out',type=Path,default=Path('extension_v3/data/era5_marylebone_2025_hourly_valid_time.csv'))
    args=ap.parse_args()
    out=args.out
    meta=out.with_suffix('.audit.json')
    if out.exists() or meta.exists():
        raise SystemExit('Output already exists; refusing to overwrite existing research data')
    with ZipFile(args.zipfile) as archive:
        assert archive.testzip() is None, 'Corrupt ZIP member'
        nc_files=[x for x in archive.infolist() if x.filename.endswith('.nc')]
        if len(nc_files)!=1:raise ValueError('Expected exactly one NetCDF member')
        member=nc_files[0]
        if member.file_size>50_000_000:raise ValueError('Unexpectedly large NetCDF member')
        raw=archive.read(member)
    with h5py.File(BytesIO(raw),'r') as f:
        if not set(EXPECTED_UNITS).issubset(f):
            raise ValueError('The download is missing requested ERA5 variables')
        for variable, expected_unit in EXPECTED_UNITS.items():
            unit=decode_attr(f[variable].attrs['units'])
            if unit!=expected_unit:
                raise ValueError(f'Unexpected unit: {variable}: {unit} != {expected_unit}')
        if decode_attr(f['valid_time'].attrs['units']) != 'seconds since 1970-01-01':
            raise ValueError('Unrecognized time units')
        timestamps=pd.to_datetime(f['valid_time'][:],unit='s',utc=True)
        expected=pd.date_range('2025-01-01 00:00:00+00:00','2025-12-31 23:00:00+00:00',freq='h')
        if not timestamps.equals(expected):
            raise ValueError('Missing, duplicated, out-of-order or unexpected UTC hourly timestamps')
        data={name:f[name][:].astype('float64') for name in EXPECTED_UNITS}
        for k,v in data.items():
            if len(v)!=len(expected) or not np.isfinite(v).all():
                raise ValueError(f'Non-finite/missing or unexpected number of observations: {k}')
        for positive_variable in ('tp','ssrd','sp','blh'):
            if np.min(data[positive_variable]) < 0:
                raise ValueError(f'Negative accumulated/positive-only variable {positive_variable}')
        lat=float(f['latitude'][()]);lon=float(f['longitude'][()])
        if abs(lat-51.5)>0.000001 or abs(lon-(-0.25))>0.000001:
            raise ValueError(f'Unexpected ERA5 grid point {lat}, {lon}; not comparable to 2021-24')
        for name in ('tp','ssrd'):
            if decode_attr(f[name].attrs['GRIB_stepType'])!='accum':
                raise ValueError(f'{name} not tagged as hourly accumulation')

    converted=pd.DataFrame({
        'valid_time_utc':timestamps.strftime('%Y-%m-%dT%H:%M:%SZ'),
        'temperature_C':data['t2m']-273.15,
        'dewpoint_C':data['d2m']-273.15,
        'wind_u10_m_s':data['u10'],
        'wind_v10_m_s':data['v10'],
        'surface_pressure_hPa':data['sp']/100.0,
        'precipitation_mm_hour_ending_at_valid_time':data['tp']*1000.0,
        'solar_radiation_W_m2_hour_ending_at_valid_time':data['ssrd']/3600.0,
        'boundary_layer_height_m':data['blh'],
    })
    out.parent.mkdir(parents=True,exist_ok=True)
    converted.to_csv(out,index=False,float_format='%.8g')
    report={
        'source_archive_file':args.zipfile.name,
        'source_archive_sha256':sha_file(args.zipfile),
        'source_netcdf_member':member.filename,
        'source_netcdf_sha256':sha256(raw).hexdigest(),
        'output_csv_sha256':sha_file(out),
        'source':'Copernicus Climate Data Store ERA5 hourly time-series single levels',
        'source_dataset_doi':'10.24381/1cf1ad76',
        'requested_location':{'latitude':51.522530,'longitude':-0.154611},
        'actual_era5_grid_point':{'latitude':lat,'longitude':lon},
        'number_of_hours':len(expected),
        'first_utc':str(timestamps[0]),
        'last_utc':str(timestamps[-1]),
        'source_variables_units':EXPECTED_UNITS,
        'converted_columns':list(converted.columns),
        'column_missing_counts':{k:int(v) for k,v in converted.isna().sum().items()},
        'source_ranges':{k:{'min':float(np.min(v)),'max':float(np.max(v))} for k,v in data.items()},
        'important_time_semantics':{
            'tp':'hourly ERA5 accumulation for hour ENDING at valid_time; historical reanalysis',
            'ssrd':'hourly ERA5 accumulation for hour ENDING at valid_time; J/m^2 divided by 3600 for W/m^2',
            'instantaneous':'representative of valid_time; historical reanalysis, not real-time issued forecasts',
            'availability':'No predictor availability as-of-origin or AURN timestamp conversion is performed in this file'
        },
        'year':2025,
        'note':'No missing value imputation, learning, forecasting, or target joins are performed by this script.'
    }
    meta.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print('PASS: ERA5 data complete, valid_time hourly, all eight variables finite, no repeated times')
    print('Grid location:',lat,lon)
    print('Created:',out)
    print('Created:',meta)

if __name__=='__main__':main()
