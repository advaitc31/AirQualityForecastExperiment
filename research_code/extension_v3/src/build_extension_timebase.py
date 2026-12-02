#!/usr/bin/env python3
"""Create explicit observation-hour and ERA5 validity-time columns, with NO target variables.

Usage from the original project root:
  python extension_v3/src/build_extension_timebase.py

This is retrospective only, not an operational availability simulation.
No original files are overwritten.  Full original timestamp labels are retained.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

ERA5_RAW = ['temperature_C', 'dewpoint_C', 'wind_u10_m_s', 'wind_v10_m_s',
            'surface_pressure_hPa', 'precipitation_mm_hour_ending_at_valid_time',
            'solar_radiation_W_m2_hour_ending_at_valid_time', 'boundary_layer_height_m']
POLLUTANTS = ['no2','o3','pm10','pm25']
BASE = ['temperature_C','dewpoint_C','wind_u10_m_s','wind_v10_m_s','surface_pressure_hPa']

def read_checked(path, time_column, keys=()):
    df = pd.read_csv(path)
    if time_column not in df:
        raise ValueError(f'{path}: missing {time_column}')
    dt = pd.to_datetime(df[time_column], utc=True, errors='raise')
    if dt.isna().any() or (dt.dt.minute != 0).any() or (dt.dt.second != 0).any():
        raise ValueError(f'{path}: invalid hourly timestamps')
    df['__ts'] = dt
    if df.duplicated(list(keys)+['__ts']).any():
        raise ValueError(f'{path}: duplicate time+site keys')
    return df

def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(2**20), b''):h.update(b)
    return h.hexdigest()

def relative_humidity(t,td):
    # Approximate RH from dewpoint for controlled weather-source comparisons.
    return (100*np.exp((17.625*td/(243.04+td))-(17.625*t/(243.04+t)))).clip(0,100)

def build(project_root: Path):
    root=Path(project_root).resolve()
    old=root/'data/raw/london_heathrow_data.csv'
    laqn=root/'extension_v3/data/laqn_multisite/laqn_full_2021_2024_unshifted.csv'
    era=root/'extension_v3/data/era5_marylebone_hourly_valid_time.csv'
    for p in [old,laqn,era]:
        if not p.is_file(): raise FileNotFoundError(str(p))

    # Source clock label for LAQN is beginning of the pollutant sampling hour.
    k=read_checked(laqn,'MeasurementDateGMT',keys=['site_code'])
    k=k[k.site_code.eq('KC1')].copy()
    if k.empty:raise ValueError('KC1 missing')
    for p in POLLUTANTS:
        k[p]=pd.to_numeric(k[f'{p}_ug_m3'],errors='coerce')
    k=k[['__ts']+POLLUTANTS]
    k.insert(0,'site_code','KC1')

    # Original AURN hour labels numerically match LAQN MY1 on the tested 2023 month.
    # That test does not establish publication/release times.
    m=read_checked(old,'timestamp')
    for p in POLLUTANTS: m[p]=pd.to_numeric(m[p],errors='coerce')
    oldcols=['temperature','humidity','pressure','wind_speed','wind_direction']
    m=m[['__ts']+POLLUTANTS+oldcols].copy()
    m.rename(columns={c:'legacy_heathrow_'+c for c in oldcols},inplace=True)
    m.insert(0,'site_code','MY1')
    combined=pd.concat([m,k],ignore_index=True,sort=False)
    combined.rename(columns={'__ts':'pollution_hour_start_utc'},inplace=True)
    combined['pollution_hour_end_utc']=combined['pollution_hour_start_utc']+pd.Timedelta(hours=1)
    combined['assumed_retrospective_issue_utc']=combined['pollution_hour_end_utc']
    combined['source_quality_flag']='not_provided_in_bulk_source'

    w=read_checked(era,'valid_time_utc')
    if len(w)!=35064: raise ValueError('Expected full 2021–2024 ERA5 timeline')
    if any(x not in w.columns for x in ERA5_RAW): raise ValueError('Missing expected ERA5 variables')
    for col in ERA5_RAW: w[col]=pd.to_numeric(w[col],errors='raise')
    if w[ERA5_RAW].isna().any().any(): raise ValueError('ERA5 missing values')
    w['derived_relative_humidity_pct']=relative_humidity(w.temperature_C,w.dewpoint_C)
    fields=ERA5_RAW+['derived_relative_humidity_pct']

    # End-aligned: fields valid at t+1 (last available pollution hour ended at t+1).
    # These are reanalysis fields; retrospective validity does NOT imply publication by t+1.
    end=w[['__ts']+fields].rename(columns={'__ts':'pollution_hour_end_utc',**{c:'era5_end_'+c for c in fields}})
    combined=combined.merge(end,on='pollution_hour_end_utc',how='left',validate='many_to_one')

    # Conservative validity-time sensitivity: use the hour t, one hour older.
    prev=w[['__ts']+fields].rename(columns={'__ts':'pollution_hour_start_utc',**{c:'era5_previous_'+c for c in fields}})
    combined=combined.merge(prev,on='pollution_hour_start_utc',how='left',validate='many_to_one')

    combined=combined.sort_values(['site_code','pollution_hour_start_utc']).reset_index(drop=True)
    if len(combined)!=70128:raise ValueError(f'Expected 70,128 rows, got {len(combined)}')
    if combined.duplicated(['site_code','pollution_hour_start_utc']).any():raise ValueError('Duplicate derived rows')
    if not (combined['pollution_hour_end_utc']>combined['pollution_hour_start_utc']).all():
        raise ValueError('Invalid sample intervals')
    # For every row, ERA5 field validity at exactly the stated assumed issue time.
    # No numeric weather variables from later than issue time enter this build.
    # This is not a data-release-time guarantee.
    for site,g in combined.groupby('site_code'):
        times=g.pollution_hour_start_utc.sort_values()
        if not times.diff().dropna().eq(pd.Timedelta(hours=1)).all():
            raise ValueError(f'Missing/duplicate timeline for {site}')
    target_cols=[c for c in combined if 'target' in c or 'forecast' in c]
    if target_cols:raise ValueError(f'Target columns forbidden at this stage: {target_cols}')
    out=root/'extension_v3/data/derived/extension_timebase_retro.csv'
    man=root/'extension_v3/docs/extension_timebase_manifest.json'
    out.parent.mkdir(parents=True,exist_ok=True)
    man.parent.mkdir(parents=True,exist_ok=True)
    if out.exists() or man.exists():
        raise FileExistsError('Derived output already exists. Do not overwrite; inspect and version the output instead.')
    # ISO-formatted UTC, not local British time; uniform and daylight-saving safe.
    for c in ['pollution_hour_start_utc','pollution_hour_end_utc','assumed_retrospective_issue_utc']:
        combined[c]=combined[c].dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    combined.to_csv(out,index=False)
    counts={}
    for site,g in combined.groupby('site_code'):
        counts[site]={p:int(g[p].notna().sum()) for p in POLLUTANTS}
        counts[site]['era5_end_available']=int(g['era5_end_temperature_C'].notna().sum())
        counts[site]['era5_previous_available']=int(g['era5_previous_temperature_C'].notna().sum())
    doc={'schema':'retro_hour_beginning_clock_v1','rows':len(combined),
         'sites':sorted(combined.site_code.unique()),
         'sample_clock':'pollution_hour_start_utc describes [t,t+1 hour); matched MY1 AURN and LAQN labels confirmed numerically on Jan 2023 NO2 and ozone',
         'issue_clock':'assumed_retrospective_issue_utc = pollutant-hour end; NOT an observed publication time',
         'era5_end':'Reanalysis validity time = pollutant hour END (same physical sampling hour for accumulated precipitation/radiation)',
         'era5_previous':'Reanalysis validity time = pollutant hour START (previous completed hour for accumulated fields)',
         'weather_availability':'UNKNOWN: ERA5 reanalysis was not necessarily released by its valid time',
         'laqn_qc_status':'UNKNOWN: site-wide API CSV does not expose individual R/P ratification flags',
         'legacy_heathrow':'Original weather clock semantics unresolved; kept with original timestamp label and not silently shifted',
         'no_future_targets_created':True,
         'one_late_era5_timestamp_missing_per_site':'2025-01-01T00:00:00Z not in requested 2021–24 ERA5 period',
         'counts':counts,
         'source_sha256':{str(p.relative_to(root)):sha256(p) for p in (old,laqn,era)},
         'derived_sha256':sha256(out)}
    man.write_text(json.dumps(doc,indent=2)+'\n')
    print('WROTE',out,'rows',len(combined))
    print('WROTE',man)
    for site,v in counts.items():print(site,v)
    print('NOTE: Retrospective validity-time features, NOT real-time available weather. No modeling performed.')
    return doc

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parents[2])
    args=parser.parse_args()
    build(args.project_root)
