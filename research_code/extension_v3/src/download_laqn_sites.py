#!/usr/bin/env python3
"""Download LAQN hourly historical CSVs non-destructively with manifests and coverage QC.

Install inside extension_v3/src. Doesn't write outside extension_v3/data/laqn_multisite
and extension_v3/docs. Original AURN/ERA5/2024 datasets remain unchanged.

Explicitly *not* a real-time availability, timestamp convention, or QA-ratification
validation. Raw MeasurementDateGMT is retained without shifting its hour.
"""
from __future__ import annotations
import argparse
import calendar
import csv
import hashlib
import io
import json
import math
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SITE_INFO = {
    "KC1": {"name":"North Kensington", "expected_header_tokens":("north ken", "kensington"), "type":"urban background"},
    "BL0": {"name":"Camden - Bloomsbury", "expected_header_tokens":("bloomsbury",), "type":"urban background / urban centre (source classification varies)"},
    "CD1": {"name":"Camden - Swiss Cottage", "expected_header_tokens":("swiss cottage", "camden"), "type":"kerbside"},
}
POLLUTANT_TOKENS = {
    "no2_ug_m3": ("nitrogen dioxide",),
    "o3_ug_m3": ("ozone",),
    "pm10_ug_m3": ("pm10 particulate",),
    "pm25_ug_m3": ("pm2.5 particulate", "pm2.5 ("),
}
FIELDS = ["site_code", "site_name", "MeasurementDateGMT"] + list(POLLUTANT_TOKENS)
URL_ROOT = "https://api.erg.ic.ac.uk/AirQuality/Data/Site/Wide"


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def month_ranges(start_year, end_year):
    for year in range(start_year, end_year+1):
        for month in range(1, 13):
            end_year_, end_month = (year + 1, 1) if month == 12 else (year, month + 1)
            yield datetime(year, month, 1), datetime(end_year_, end_month, 1)


def make_url(site, start, end):
    if site not in SITE_INFO:
        raise ValueError('Unsupported site code: '+site)
    return (f"{URL_ROOT}/SiteCode={site}/StartDate={start.strftime('%d-%b-%Y')}"
            f"/EndDate={end.strftime('%d-%b-%Y')}/csv")


def parse_csv(data, site, start, end):
    text = data.decode('utf-8-sig', errors='replace')
    if text.lstrip().startswith('<') or '<html' in text[:200].lower():
        raise ValueError(f'{site} returned HTML/XML rather than the documented CSV')
    reader = csv.DictReader(io.StringIO(text, newline=''))
    if not reader.fieldnames or 'MeasurementDateGMT' not in reader.fieldnames:
        raise ValueError(f'{site} response is not a site-wide CSV with MeasurementDateGMT; header={reader.fieldnames}')
    colmap = {}
    for dest, variants in POLLUTANT_TOKENS.items():
        matching = [c for c in reader.fieldnames if c and any(v in c.lower() for v in variants)
                    and ('ug/m3' in c.lower() or 'µg/m3' in c.lower() or 'μg/m3' in c.lower())]
        if len(matching) > 1:
            raise ValueError(f'{site}: ambiguous {dest} columns {matching}; manual instrument selection required')
        colmap[dest] = matching[0] if matching else None
    if not any(colmap.values()):
        raise ValueError(f'{site}: no target pollutant columns. Wrong site or changed export format.')
    # Guard against a valid but different station being mislabeled.
    fieldheader = ' '.join(reader.fieldnames).lower()
    if not any(x in fieldheader for x in SITE_INFO[site]['expected_header_tokens']):
        raise ValueError(f'{site}: unexpected station header. Verify mapping: {reader.fieldnames}')
    records, excluded, duplicate = [], [], []
    seen = set()
    for line_no, raw in enumerate(reader, 2):
        stamp = (raw.get('MeasurementDateGMT') or '').strip()
        try:
            t = datetime.strptime(stamp, '%Y-%m-%d %H:%M')
        except ValueError:
            raise ValueError(f'{site}: invalid timestamp at CSV line {line_no}: {stamp!r}')
        values = {}
        for dest, source in colmap.items():
            s = (raw.get(source) or '').strip() if source else ''
            if s:
                try:
                    v = float(s)
                except ValueError:
                    raise ValueError(f'{site}: non-numeric {dest} at {stamp}: {s!r}')
                if not math.isfinite(v):
                    raise ValueError(f'{site}: nonfinite {dest} at {stamp}')
                values[dest] = v
            else:
                values[dest] = ''
        if t < start or t >= end:
            excluded.append({'timestamp':stamp, 'nonempty':sum(isinstance(v,float) for v in values.values())})
            continue
        if stamp in seen:
            duplicate.append(stamp)
            continue
        seen.add(stamp)
        records.append({'site_code': site, 'site_name': SITE_INFO[site]['name'], 'MeasurementDateGMT':stamp, **values})
    if duplicate:
        raise ValueError(f'{site}: duplicate in-range timestamps: {duplicate[:5]}')
    expected = int((end-start).total_seconds()/3600)
    if len(records) > expected:
        raise ValueError(f'{site}: more in-range timestamps ({len(records)}) than expected {expected}')
    # Catch wrong site, server error hidden inside CSV, empty historical chunks.
    if not records:
        raise ValueError(f'{site}: no in-range records {start:%Y-%m}')
    return records, {'columns_selected':colmap, 'source_rows':len(records)+len(excluded),
                     'in_range_rows':len(records), 'expected_hours':expected,
                     'excluded_outside_requested_interval':excluded,
                     'nonempty_excluded_boundary_rows':sum(x['nonempty']>0 for x in excluded),
                     'in_range_nonmissing_by_pollutant': {k:sum(isinstance(r[k],float) for r in records) for k in POLLUTANT_TOKENS}}


def download_bytes(url, retries=3, delay=1):
    last = None
    for attempt in range(retries):
        try:
            req=Request(url, headers={'User-Agent':'AcademicDataAudit/1.0 (historical air quality research; LAQN public API)',
                                     'Accept':'text/csv,text/plain,*/*'})
            with urlopen(req, timeout=55) as response:
                code=response.status
                ctype=response.headers.get('Content-Type', '')
                blob=response.read()
            if code != 200 or not blob:
                raise ValueError(f'HTTP {code} or empty response')
            return blob, code, ctype
        except (HTTPError, URLError, TimeoutError, ValueError) as ex:
            last = ex
            if attempt < retries-1:
                time.sleep(delay * (2**attempt))
    raise RuntimeError(f'API download failed after {retries} tries for {url}: {last}')


def atomic_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name+'.partial')
    tmp.write_bytes(data)
    tmp.replace(path)


def process_site_month(root, site, start, end):
    folder=root/'data'/'laqn_multisite'/'raw'/site
    stem=f'{site}_{start:%Y_%m}'
    raw_path=folder/(stem+'.csv')
    manifest_path=folder/(stem+'.json')
    url=make_url(site,start,end)
    reused=False
    if raw_path.exists() and manifest_path.exists():
        prior=json.loads(manifest_path.read_text())
        data=raw_path.read_bytes()
        if prior.get('url') != url or prior.get('sha256') != hash_bytes(data):
            raise ValueError(f'Existing raw file does not match its manifest: {raw_path}; refusing overwrite')
        reused=True
        code=prior.get('http_status',200)
        ctype=prior.get('content_type','unknown')
    elif raw_path.exists() or manifest_path.exists():
        raise ValueError(f'One of raw CSV or manifest is missing: {raw_path}; refusing overwrite')
    else:
        data,code,ctype=download_bytes(url)
    # Parse and check *before* saving new raw bytes.
    records,qc=parse_csv(data,site,start,end)
    if not reused:
        atomic_bytes(raw_path,data)
        manifest={'site_code':site, 'site_name':SITE_INFO[site]['name'], 'url':url,
                  'retrieved_at_utc':datetime.now(timezone.utc).isoformat(),
                  'http_status':code,'content_type':ctype,'sha256':hash_bytes(data),'raw_bytes':len(data),
                  'raw_timestamp_semantics':'UNVERIFIED: measurement column MeasurementDateGMT; no shift applied',
                  'ratification':'UNKNOWN: site-wide CSV has no row-level ratification flags',
                  'source_quality':'Neither ratification nor operational availability is established',**qc}
        atomic_bytes(manifest_path,json.dumps(manifest,indent=2).encode())
    return records, qc, reused


def write_csv(path,rows,fieldnames):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=fieldnames,extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def merge_rows(all_records):
    d={}
    for row in all_records:
        k=(row['site_code'],row['MeasurementDateGMT'])
        if k in d:
            if row != d[k]:
                raise ValueError(f'Conflicting same-hour observations across monthly chunks: {k}')
            continue
        d[k]=row
    return sorted(d.values(),key=lambda x:(x['site_code'],x['MeasurementDateGMT']))


def coverage(rows,sites,start,end):
    record_map={(r['site_code'],r['MeasurementDateGMT']):r for r in rows}
    results=[]
    for site in sites:
        for year in range(start.year,end.year+1):
            a=datetime(year,1,1); b=datetime(year+1,1,1)
            # Probe mode only retrieves January; avoid reporting 1/12 months as annual coverage.
            if (end-start).days <= 32:
                a=start;b=end
            hours=int((b-a).total_seconds()/3600)
            current=a
            present=[]
            while current<b:
                present.append(record_map.get((site,current.strftime('%Y-%m-%d %H:%M'))))
                current+=timedelta(hours=1)
            for pollutant in POLLUTANT_TOKENS:
                valid=sum(r is not None and isinstance(r[pollutant],float) for r in present)
                records=sum(r is not None for r in present)
                results.append({'site_code':site,'site_name':SITE_INFO[site]['name'],
                                'period_start_inclusive':a.isoformat(), 'period_end_exclusive':b.isoformat(),
                                'pollutant':pollutant,'expected_hours':hours,'timestamp_rows':records,
                                'valid_hours':valid, 'valid_percent':round(valid*100/hours,3),
                                'missing_hours':hours-valid,
                                'quality_flags':'NOT INCLUDED IN API CSV: ratification unverified'})
            if (end-start).days <= 32:
                break
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--probe',action='store_true',help='Fetch Jan 2023 for BL0, CD1, KC1')
    group.add_argument('--full',action='store_true',help='Fetch Jan 2021–Dec 2024 for all three sites')
    p.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parents[1],
                   help='Path to extension_v3 (default: parent of src)')
    p.add_argument('--pause',type=float,default=0.3,help='Polite pause between web requests')
    opts=p.parse_args()
    root=opts.project_root.resolve()
    sites=('BL0','CD1','KC1')
    chunks=([ (datetime(2023,1,1),datetime(2023,2,1)) ] if opts.probe
            else list(month_ranges(2021,2024)))
    records=[];issues=[]
    print('LAQN public historical API; no input-hour shifting, no QA/ratification flags.')
    print('Sites:', ', '.join(f'{s}={SITE_INFO[s]["name"]}' for s in sites))
    for s in sites:
        for a,b in chunks:
            try:
                subset,qc,reused=process_site_month(root,s,a,b)
            except Exception as e:
                print(f'ERROR {s} {a:%Y-%m}: {e}',file=sys.stderr)
                print('Already downloaded monthly raw files are preserved; fix the error and rerun.',file=sys.stderr)
                raise SystemExit(1)
            records.extend(subset)
            short=', '.join(f'{k}={v}' for k,v in qc['in_range_nonmissing_by_pollutant'].items())
            print(f'{s} {a:%Y-%m} {"CACHED" if reused else "OK"} rows={len(subset)} {short} '
                  f'out-of-month-rows={len(qc["excluded_outside_requested_interval"])}')
            if not reused and opts.pause: time.sleep(opts.pause)
    records=merge_rows(records)
    label='probe_2023_01' if opts.probe else 'full_2021_2024'
    normalized=root/'data'/'laqn_multisite'/f'laqn_{label}_unshifted.csv'
    write_csv(normalized,records,FIELDS)
    a,b=chunks[0][0],chunks[-1][1]
    report=coverage(records,sites,a,b)
    audit_path=root/'docs'/f'laqn_coverage_{label}.csv'
    write_csv(audit_path,report,list(report[0].keys()))
    print('\nComplete. Unshifted consolidated CSV:',normalized)
    print('Coverage report:',audit_path)
    print('WARNING: do not merge into forecasting training until hour semantics and QA are audited.')
    print('WARNING: a missing pollutant is blank, never zero. Site-wide API does not carry QA flags.')
    for q in report:
        print(f'  {q["site_code"]} {q["period_start_inclusive"][:7]} {q["pollutant"]}: '
              f'{q["valid_hours"]}/{q["expected_hours"]} ({q["valid_percent"]}%)')

if __name__=='__main__':
    main()
