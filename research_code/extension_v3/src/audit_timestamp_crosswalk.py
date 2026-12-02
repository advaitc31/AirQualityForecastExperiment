#!/usr/bin/env python3
"""Read-only input timestamp audit; optional cross-source MY1 probe.

Run from air_quality_resubmission project root. Does not modify original data,
protocol, prediction CSVs, or model code. Produces extension_v3/docs audit files.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import urllib.request

import numpy as np
import pandas as pd

ROOT = Path('extension_v3')
DOCS = ROOT / 'docs'
DATA = ROOT / 'data' / 'timestamp_crosswalk'
SOURCE = Path('data/raw/aurn_source_original.csv')
HEATHROW = Path('data/raw/london_heathrow_data.csv')
LAQN = ROOT / 'data/laqn_multisite/laqn_full_2021_2024_unshifted.csv'
ERA5 = ROOT / 'data/era5_marylebone_hourly_valid_time.csv'
URL = ('https://api.erg.ic.ac.uk/AirQuality/Data/Site/Wide/'
       'SiteCode=MY1/StartDate=01-Jan-2023/EndDate=01-Feb-2023/csv')


def source_audit(filename, timecol, source, utc_format=None, group=None):
    if not filename.exists():
        raise FileNotFoundError(f'Missing required input: {filename}')
    cols = [timecol] + ([group] if group else [])
    t = pd.read_csv(filename, usecols=cols, dtype=str)
    dt = pd.to_datetime(t[timecol], utc=True, errors='raise', format=utc_format)
    if dt.isna().any():
        raise ValueError(f'{source}: empty dates')
    keys = pd.DataFrame({'time':dt})
    if group:
        keys['group'] = t[group]
    duplicates = int(keys.duplicated().sum())
    times = pd.DatetimeIndex(dt)
    if not ((times.minute == 0).all() and (times.second == 0).all()):
        raise ValueError(f'{source}: non-hour timestamps')
    counts = {'source':source,'path':str(filename), 'rows':len(t),
        'first_timestamp_utc':dt.min().isoformat(),
        'last_timestamp_utc':dt.max().isoformat(),
        'duplicate_time_keys':duplicates,
        'timestamp_column':timecol,
        'timestamp_is_measurement_time_not_release_time':True}
    if group:
        counts['site_counts'] = t.groupby(group).size().astype(int).to_dict()
    return counts


def crosswalk_diagnostics(aurn, laqn):
    """Diagnostic only. A temporal shift must NOT be selected by performance."""
    aurn['date'] = pd.to_datetime(aurn['date'], utc=True)
    laqn['MeasurementDateGMT'] = pd.to_datetime(laqn['MeasurementDateGMT'], utc=True)
    results=[]
    names={'no2': 'Nitrogen Dioxide', 'o3':'Ozone',
           'pm10':'PM10 Particulate','pm2.5':'PM2.5 Particulate'}
    for a_col, name in names.items():
        hits = [c for c in laqn.columns if name.lower() in c.lower() and 'ug/m3' in c.lower()]
        if len(hits) != 1:
            results.append({'pollutant':a_col,'status':f'candidate_columns={len(hits)}',
                            'offset_hours':None,'matched_pairs':0})
            continue
        l = laqn[['MeasurementDateGMT', hits[0]]].copy()
        l['la_value'] = pd.to_numeric(l[hits[0]],errors='coerce')
        l = l[['MeasurementDateGMT','la_value']].drop_duplicates('MeasurementDateGMT')
        a = aurn[['date',a_col]].copy()
        a['au_value'] = pd.to_numeric(a[a_col],errors='coerce')
        a = a[['date','au_value']].drop_duplicates('date')
        for offset in [-2,-1,0,1,2]:
            l['aligned_aurn_time'] = l['MeasurementDateGMT'] + pd.Timedelta(hours=offset)
            m = l.merge(a, left_on='aligned_aurn_time',right_on='date',how='inner')
            m = m.dropna(subset=['la_value','au_value'])
            n=len(m)
            row={'pollutant':a_col,'status':'comparison', 'offset_hours':offset,
                 'matched_pairs':n, 'mae_ug_m3':None, 'correlation':None,
                 'median_difference_ug_m3':None}
            if n:
                row['mae_ug_m3'] = round(float(np.mean(np.abs(m.la_value-m.au_value))),5)
                row['median_difference_ug_m3'] = round(float(np.median(m.la_value-m.au_value)),5)
            if n>2 and m.la_value.std()>0 and m.au_value.std()>0:
                row['correlation'] = round(float(m.la_value.corr(m.au_value)),6)
            results.append(row)
    return results


def api_probe():
    DATA.mkdir(parents=True,exist_ok=True)
    req = urllib.request.Request(URL,headers={'User-Agent':'AirQualityAcademicAudit/1.0'})
    try:
        with urllib.request.urlopen(req,timeout=45) as r:
            status=r.status; content_type=r.headers.get('Content-Type','')
            body=r.read()
    except Exception as e:
        return {'probe_status':'network_error', 'details':str(e), 'url':URL},None
    sha=hashlib.sha256(body).hexdigest()
    report={'probe_status':'downloaded','http_status':status,
            'content_type':content_type,'bytes':len(body),'sha256':sha,'url':URL}
    try:
        content=body.decode('utf-8-sig')
        reader=csv.reader(io.StringIO(content))
        header=next(reader)
        if 'MeasurementDateGMT' not in header:
            raise ValueError('Expected MeasurementDateGMT header missing')
        frame=pd.read_csv(io.StringIO(content))
        frame['MeasurementDateGMT']=pd.to_datetime(frame.MeasurementDateGMT,utc=True,errors='coerce')
        frame=frame.loc[(frame.MeasurementDateGMT>=pd.Timestamp('2023-01-01',tz='UTC')) &
                        (frame.MeasurementDateGMT<pd.Timestamp('2023-02-01',tz='UTC'))]
        report['january_rows']=len(frame)
        report['numeric_counts']={c:int(pd.to_numeric(frame[c],errors='coerce').notna().sum())
                                  for c in frame if c!='MeasurementDateGMT'}
        if len(frame)<100 or not any(v>100 for v in report['numeric_counts'].values()):
            report['probe_status']='insufficient_source_data'
            return report,None
        rawpath=DATA/'MY1_2023_01_LAQN_original.csv'
        if rawpath.exists():
            current=hashlib.sha256(rawpath.read_bytes()).hexdigest()
            if current!=sha:
                raise RuntimeError(f'Existing MY1 source at {rawpath} has different checksum; do not overwrite')
        else:
            rawpath.write_bytes(body)
        report['saved_original_path']=str(rawpath)
        return report,frame
    except Exception as e:
        report['probe_status']='invalid_or_unexpected_response'
        report['details']=str(e)
        return report,None


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--probe-my1',action='store_true',help='Optional small official LAQN API fetch for AURN/LAQN crosswalk')
    args=ap.parse_args()
    DOCS.mkdir(parents=True,exist_ok=True)
    inventory=[
       source_audit(SOURCE,'date','AURN MY1 original',group='code'),
       source_audit(HEATHROW,'timestamp','Existing 2024 locked AURN/Heathrow join'),
       source_audit(LAQN,'MeasurementDateGMT','LAQN downloaded stations',group='site_code'),
       source_audit(ERA5,'valid_time_utc','ERA5 Marylebone grid validity times')]
    inv={'audit_utc':datetime.now(timezone.utc).isoformat(),
         'source_inventory':inventory,
         'critical_caveats':[
          'No fetched record contains a verified actual public-release timestamp.',
          'Do not infer AURN or LAQN start/end-of-hour convention from numerical alignment alone.',
          'ERA5 reanalysis valid_time is not its operational availability time.',
          'ERA5 precipitation and radiation are totals for the hour ending at valid_time.',
          'Any matched table must separate measurement interval from data availability.'
         ]}
    (DOCS/'timestamp_source_inventory.json').write_text(json.dumps(inv,indent=2)+'\n')
    print('PASS: inventory of original AURN, locked joined data, LAQN and ERA5 timestamps')
    for x in inventory:
        print(f"  {x['source']}: {x['rows']} rows; {x['duplicate_time_keys']} duplicate source/time keys")
    if args.probe_my1:
        report,frame=api_probe()
        (DOCS/'my1_laqn_probe_report.json').write_text(json.dumps(report,indent=2)+'\n')
        print('MY1 same-station official API probe:',report['probe_status'])
        if frame is not None:
            orig=pd.read_csv(SOURCE)
            orig=orig.loc[orig.code.astype(str).str.upper()=='MY1']
            rows=crosswalk_diagnostics(orig,frame)
            p=DOCS/'my1_aurn_laqn_time_offset_diagnostic.csv'
            pd.DataFrame(rows).to_csv(p,index=False)
            print('Wrote same-station lag diagnostics:',p)
        else:
            print('No usable MY1 overlap in this probe; timeline conventions remain unresolved.')
        print('Probe report:',DOCS/'my1_laqn_probe_report.json')
    print('Written:',DOCS/'timestamp_source_inventory.json')
    print('No predictions or original data were modified.')

if __name__=='__main__':main()
