"""Coverage-only AURN audit for 2021-2024. Does not fit or evaluate models.

Run from existing project root:
    python extension_v3/src/audit_station_coverage.py

Keeps the original R downloads unchanged. Collapses identical/non-conflicting duplicate
rows only for computing descriptive coverage. If conflicts exist, errors explicitly.
Does not assume that UK-AIR hour-ending records are equivalent to ERA5 timestamps.
"""
from __future__ import annotations

import calendar
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('extension_v3')
RAW = ROOT/'data'/'monitoring_raw'
DOCS = ROOT/'docs'
SITES = {
    'CLL2': ('London Bloomsbury', 'urban_background', 51.522290, -0.125889),
    'KC1': ('London N. Kensington', 'urban_background', 51.521050, -0.213419),
    'CA1': ('Camden Kerbside', 'urban_traffic', 51.544233, -0.175228),
}
POLLUTANTS = {'pm25': 'pm2.5', 'pm10':'pm10', 'o3':'o3', 'no2':'no2'}
BOUNDS = {'pm25': (0,500), 'pm10': (0,600), 'o3': (0,300), 'no2': (0,400)}


def load_and_check(path:Path, code:str) -> tuple[pd.DataFrame,int]:
    frame=pd.read_csv(path, low_memory=False)
    if 'timestamp_utc' not in frame.columns:
        raise ValueError(f'Missing timestamp_utc: {path}')
    if 'site_requested' not in frame.columns or not frame.site_requested.eq(code).all():
        raise ValueError(f'Incorrect requested site identifier in {path}')
    # Check actual code too, if downloader returned one.
    if 'code' in frame.columns:
        actual=frame['code'].dropna().astype(str).str.upper().unique()
        if len(actual) and not set(actual)=={code}:
            raise ValueError(f'Unexpected downloaded site code in {path}: {actual}')
    stamp=pd.to_datetime(frame.timestamp_utc, utc=True, errors='raise')
    if stamp.isna().any():
        raise ValueError(f'Missing timestamp at {path}')
    # AURN metadata and QC columns remain in original CSV, which is not modified.
    frame=frame.assign(timestamp_utc=stamp).set_index('timestamp_utc').sort_index()
    full_start=pd.Timestamp('2021-01-01',tz='UTC')
    full_end=pd.Timestamp('2025-01-01',tz='UTC')
    if (frame.index < full_start).any() or (frame.index >= full_end).any():
        raise ValueError(f'{code}: timestamps outside requested years 2021-2024')
    if (frame.index.minute!=0).any() or (frame.index.second!=0).any():
        raise ValueError(f'{code}: non-hourly timestamps found')
    duplicates=int(frame.index.duplicated(keep=False).sum())
    if duplicates:
        # Collapse only non-conflicting numeric concentrations. Never average conflicting readings.
        for p,col in POLLUTANTS.items():
            if col in frame.columns:
                nunique=frame.groupby(level=0)[col].nunique(dropna=True)
                conflict=nunique[nunique>1]
                if len(conflict):
                    raise ValueError(f'{code}: {len(conflict)} timestamps have CONFLICTING {col} concentrations; investigate source manually')
        # Original rows remain unchanged in the raw file. First non-missing per pollutant.
        concentration={col:pd.to_numeric(frame[col],errors='coerce') if col in frame.columns else pd.Series(np.nan,index=frame.index)
                       for col in POLLUTANTS.values()}
        reduced=pd.DataFrame(concentration).groupby(level=0).first()
    else:
        reduced=frame.copy()
    for p,col in POLLUTANTS.items():
        if col not in reduced.columns:
            reduced[col]=np.nan
        reduced[col]=pd.to_numeric(reduced[col],errors='coerce')
    return reduced, duplicates


def longest_gap(arr) -> int:
    longest=running=0
    for missing in arr:
        running=running+1 if missing else 0
        longest=max(longest,running)
    return longest


def coverage_for_site(path:Path, code:str):
    df,dup=load_and_check(path,code)
    site,category,lat,lon=SITES[code]
    records=[]
    for yr in range(2021,2025):
        hours=8784 if calendar.isleap(yr) else 8760
        hours_index=pd.date_range(f'{yr}-01-01',periods=hours,freq='h',tz='UTC')
        f=df.reindex(hours_index)
        for p,col in POLLUTANTS.items():
            a=f[col]
            lower,upper=BOUNDS[p]
            valid=a.notna()&np.isfinite(a)&(a>=lower)&(a<=upper)
            rows={
                'site_code':code,'site':site,'environment':category,
                'latitude':lat,'longitude':lon,'year':yr,'pollutant':p,
                'year_hours':hours,'raw_present_n':int(a.notna().sum()),
                'valid_qc_n':int(valid.sum()),
                'valid_qc_pct':round(100*valid.mean(),3),
                'nonfinite_or_outside_bounds_n':int((a.notna()&~valid).sum()),
                'longest_missing_or_invalid_gap_hours':longest_gap(~valid.to_numpy()),
                'duplicate_source_rows_in_4y':dup,
                'coverage_threshold_example_75pct':bool(valid.mean()>=.75),
            }
            records.append(rows)
    return records


def main():
    DOCS.mkdir(parents=True,exist_ok=True)
    records=[]
    for code in SITES:
        path=RAW/f'aurn_{code.lower()}_2021_2024.csv'
        if not path.exists():
            raise SystemExit(f'MISSING: {path}\nRun Rscript extension_v3/src/download_stations.R first')
        print('Auditing:', path, flush=True)
        records+=coverage_for_site(path,code)
    out=DOCS/'aurn_station_coverage_2021_2024.csv'
    if out.exists():
        raise SystemExit(f'{out} already exists; archive it rather than overwriting')
    report=pd.DataFrame(records)
    assert len(report)==3*4*4
    report.to_csv(out,index=False)
    print('\nPERCENT QC-ELIGIBLE HOURLY COVERAGE (descriptive; not model results):')
    print(report.pivot_table(index=['site_code','pollutant'],columns='year',values='valid_qc_pct').to_string())
    print('\nSaved:',out)
    print('Do NOT train models until timing and site/pollutant cohort decisions are frozen.')


if __name__=='__main__':
    main()
