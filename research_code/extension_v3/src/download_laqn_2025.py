#!/usr/bin/env python3
"""Download MY1 and KC1 2025 historical hourly pollution values via LAQN API.

Does not run models, move timestamps, fill missing pollutant values, or interpret
API site-wide CSV values as ratified. Uses the existing validated 2021–24
`download_laqn_sites.py` parser and caching/manifests. Retains the old data.

Run from project root: python extension_v3/src/download_laqn_2025.py --probe
Then:                python extension_v3/src/download_laqn_2025.py --full
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import download_laqn_sites as base
except ImportError as exc:
    raise SystemExit('Missing extension_v3/src/download_laqn_sites.py; keep the original multisite patch installed.') from exc

# Do not modify the original downloader's on-disk code or its 2021-2024 results.
base.SITE_INFO['MY1'] = {'name': 'Marylebone Road',
    'expected_header_tokens': ('marylebone road',), 'type': 'urban roadside'}
SITES = ('MY1','KC1')
YEAR=2025


def sha(path:Path)->str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def audit_coverage(rows, sites, start, end):
    d={(r['site_code'],r['MeasurementDateGMT']):r for r in rows}
    if len(d)!=len(rows):
        raise ValueError('Duplicate station-hour keys in 2025 records')
    expected=int((end-start).total_seconds()/3600)
    results=[]
    for site in sites:
        hours=[]
        clock=start
        while clock<end:
            hours.append(d.get((site,clock.strftime('%Y-%m-%d %H:%M'))))
            clock+=timedelta(hours=1)
        for p in base.POLLUTANT_TOKENS:
            valid=sum(x is not None and isinstance(x[p],float) for x in hours)
            results.append({'site_code':site,'pollutant':p,
              'start_inclusive_utc':start.isoformat()+'Z',
              'end_exclusive_utc':end.isoformat()+'Z',
              'expected_hours':expected,
              'timestamp_rows':sum(x is not None for x in hours),
              'nonmissing_hours':valid,
              'nonmissing_percent':round(100*valid/expected,3),
              'missing_hours':expected-valid,
              'ratification_status':'UNKNOWN: not included in LAQN site-wide API'})
    return results


def guarded_write(path: Path, data: bytes):
    if path.exists():
        if path.read_bytes()!=data:
            raise FileExistsError(f'{path} already exists with different content; refusing overwrite')
        return 'already identical'
    path.parent.mkdir(parents=True, exist_ok=True)
    base.atomic_bytes(path,data)
    return 'created'


def serialize_csv(rows,columns):
    import io
    f=io.StringIO(newline='')
    w=csv.DictWriter(f,fieldnames=columns,lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return f.getvalue().encode('utf-8')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    opts=ap.add_mutually_exclusive_group(required=True)
    opts.add_argument('--probe',action='store_true',help='January 2025 connectivity/format check')
    opts.add_argument('--full',action='store_true',help='Jan-Dec 2025 MY1 + KC1; 24 monthly requests')
    ap.add_argument('--pause',type=float,default=0.3,help='Pause between new API requests')
    args=ap.parse_args()
    root=Path(__file__).resolve().parents[1]
    months = [(datetime(2025,1,1),datetime(2025,2,1))] if args.probe else list(base.month_ranges(2025,2025))
    all_rows=[]
    print('2025 LAQN data-only acquisition; no model performance tests.')
    for site in SITES:
        for start,end in months:
            rows,qc,cached=base.process_site_month(root,site,start,end)
            all_rows.extend(rows)
            label=', '.join(f'{k}:{v}' for k,v in qc['in_range_nonmissing_by_pollutant'].items())
            print(f'{site} {start:%Y-%m}: {"CACHED" if cached else "OK"} '
                  f'rows={len(rows)} {label}')
            if not cached and args.pause: time.sleep(args.pause)
    all_rows=base.merge_rows(all_rows)
    start,end=months[0][0],months[-1][1]
    expected=int((end-start).total_seconds()/3600)
    for site in SITES:
        n=sum(r['site_code']==site for r in all_rows)
        if n!=expected:
            print(f'WARNING {site}: only {n}/{expected} timestamp rows; coverage will reflect missing hours.',file=sys.stderr)
    label='probe_2025_01' if args.probe else '2025'
    out=root/'data'/'laqn_multisite'/f'laqn_my1_kc1_{label}_unshifted.csv'
    status=guarded_write(out,serialize_csv(all_rows,base.FIELDS))
    report=audit_coverage(all_rows,SITES,start,end)
    cov_path=root/'docs'/f'laqn_my1_kc1_{label}_coverage.csv'
    guarded_write(cov_path,serialize_csv(report,list(report[0].keys())))
    manifests={}
    for site in SITES:
        for a,b in months:
            raw=root/'data'/'laqn_multisite'/'raw'/site/f'{site}_{a:%Y_%m}.csv'
            meta=raw.with_suffix('.json')
            details=json.loads(meta.read_text())
            if sha(raw)!=details['sha256']:
                raise ValueError('Downloaded raw API data no longer matches its manifest: '+str(raw))
            manifests[f'{site}_{a:%Y-%m}']={'csv_sha256':sha(raw),'manifest_sha256':sha(meta),
                                          'url':details['url']}
    audit={'year':2025,'site_codes':list(SITES),'time_semantics':'LAQN printed MeasurementDateGMT labels unchanged',
           'ratification':'UNKNOWN: source LAQN site-wide CSV has no per-observation quality flags',
           'forecast_evaluation':'NOT RUN; no model, performance, episode, or weather comparisons',
           'status':status,'n_rows':len(all_rows),'expected_hours_per_site':expected,
           'coverage_file':str(cov_path.relative_to(root)),
           'consolidated_file':str(out.relative_to(root)),
           'consolidated_sha256':sha(out),'source_month_manifests':manifests,
           'generated_at_utc':datetime.now(timezone.utc).isoformat()}
    a_path=root/'docs'/f'laqn_my1_kc1_{label}_manifest.json'
    # Record the completed download separately; do not overwrite an existing manifest.
    if a_path.exists():
        previous=json.loads(a_path.read_text())
        if previous.get('consolidated_sha256')!=sha(out):
            raise ValueError('Prior 2025 manifest conflicts with new data: '+str(a_path))
        print('Existing manifest checked:',a_path)
    else:
        base.atomic_bytes(a_path,(json.dumps(audit,indent=2,sort_keys=True)+'\n').encode())
    print('CSV:',out)
    print('COVERAGE:',cov_path)
    print('MANIFEST:',a_path)
    for q in report:
        print(f'  {q["site_code"]} {q["pollutant"]}: '
              f'{q["nonmissing_hours"]}/{q["expected_hours"]} ({q["nonmissing_percent"]}%)')
    print('Do NOT run forecasting models until a 2025 protocol is locked.')

if __name__=='__main__':main()
