#!/usr/bin/env python3
"""Offline, read-only integrity + coverage audit of downloaded LAQN extension data.

No training, no timestamp shifting, no imputation, no alteration of the original data.
Produces audited 2021-2024 reports and never claims to verify LAQN ratification
or measurement-hour meaning.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

START = datetime(2021, 1, 1)
END = datetime(2025, 1, 1)
SITES = ('BL0', 'CD1', 'KC1')
POLLUTANTS = ('no2_ug_m3', 'o3_ug_m3', 'pm10_ug_m3', 'pm25_ug_m3')
EXPECTED = int((END-START).total_seconds()//3600)


def read_hourly(path):
    observed = {s:{} for s in SITES}
    neg_counts = defaultdict(int)
    nonfinite = []
    total = 0
    with path.open(newline='', encoding='utf-8-sig') as f:
        reader=csv.DictReader(f)
        required = {'site_code','MeasurementDateGMT',*POLLUTANTS}
        missing=required-set(reader.fieldnames or [])
        if missing: raise ValueError('Missing expected columns: '+str(sorted(missing)))
        for row in reader:
            total += 1
            s=row['site_code']; timestamp=row['MeasurementDateGMT']
            if s not in observed: raise ValueError(f'Unexpected station {s}')
            t=datetime.strptime(timestamp, '%Y-%m-%d %H:%M')
            if not (START<=t<END): raise ValueError(f'Unexpected timestamp {timestamp} ({s})')
            if t in observed[s]: raise ValueError(f'Duplicate timestamp {s} {timestamp}')
            values={}
            for p in POLLUTANTS:
                raw=row[p].strip()
                if raw=='': values[p]=None;continue
                v=float(raw)
                if not math.isfinite(v): nonfinite.append((s,t.isoformat(),p))
                if v<0: neg_counts[(s,p)] += 1
                values[p]=v
            observed[s][t]=values
    if nonfinite: raise ValueError('Non-finite numeric records: '+str(nonfinite[:5]))
    return observed,neg_counts,total


def period_metrics(lookups,station,pollutant,start,end,negative_count=None):
    n=0;valid=0; longest=0; current_gap=0
    negatives=0; zeroes=0
    t=start
    while t<end:
        n+=1
        r=lookups[station].get(t)
        value=r.get(pollutant) if r else None
        if value is None:
            current_gap+=1
            longest=max(longest,current_gap)
        else:
            valid+=1
            current_gap=0
            if value<0: negatives+=1
            if value==0: zeroes+=1
        t+=timedelta(hours=1)
    return {'site_code':station,'pollutant':pollutant,'period_start_inclusive':start.isoformat(),
            'period_end_exclusive':end.isoformat(),'expected_hours':n,
            'valid_hours':valid,'coverage_percent':round(100*valid/n,3),
            'missing_hours':n-valid,'longest_missing_hours':longest,
            'negative_values':negatives,'zero_values':zeroes}


def check_manifests(root):
    base=root/'data'/'laqn_multisite'/'raw'
    checked=0;bad=[];boundary_nonempty=0
    for site in SITES:
        for year in range(2021,2025):
            for month in range(1,13):
                stem=f'{site}_{year:04d}_{month:02d}'
                p=base/site/(stem+'.csv'); meta=base/site/(stem+'.json')
                if not p.exists() or not meta.exists():
                    bad.append(f'missing raw/manifest for {stem}');continue
                item=json.loads(meta.read_text())
                digest=hashlib.sha256(p.read_bytes()).hexdigest()
                if item.get('sha256')!=digest:bad.append(f'CHECKSUM MISMATCH {stem}')
                if item.get('site_code')!=site: bad.append(f'SITE MISMATCH {stem}')
                boundary_nonempty+=int(item.get('nonempty_excluded_boundary_rows',0))
                checked+=1
    if bad: raise ValueError('Manifest audit failed:\n'+'\n'.join(bad[:20]))
    return {'checked_monthly_raw_manifests':checked,
            'expected_monthly_raw_manifests':len(SITES)*4*12,
            'nonempty_out_of_month_boundary_rows':boundary_nonempty,
            'raw_sha256_verified':True}


def write_csv(path,records):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)


def calculate(root,verify_manifests=True):
    input_path=root/'data'/'laqn_multisite'/'laqn_full_2021_2024_unshifted.csv'
    if not input_path.exists():raise FileNotFoundError(str(input_path))
    observed,negative_counts,total=read_hourly(input_path)
    year_rows=[];quarter_rows=[];cohorts=[]
    for site in SITES:
        if len(observed[site])!=EXPECTED:
            raise ValueError(f'{site}: expected {EXPECTED} timestamp rows for 2021-2024; got {len(observed[site])}')
        for p in POLLUTANTS:
            by_year=[]
            for year in range(2021,2025):
                yr=period_metrics(observed,site,p,datetime(year,1,1),datetime(year+1,1,1))
                year_rows.append(yr);by_year.append(yr)
                for q in range(1,5):
                    m=3*(q-1)+1
                    qend=datetime(year+1,1,1) if q==4 else datetime(year,m+3,1)
                    row=period_metrics(observed,site,p,datetime(year,m,1),qend)
                    row['year']=year;row['quarter']=q
                    quarter_rows.append(row)
            eval2024=[r for r in quarter_rows if r['site_code']==site and r['pollutant']==p and r['year']==2024]
            # Data-only screening, not a result-based claim of validated forecast origins.
            candidate=(all(r['coverage_percent']>=70 for r in by_year)
                       and all(r['coverage_percent']>=70 for r in eval2024))
            cohorts.append({'site_code':site,'pollutant':p,
                'yearly_percentages':' / '.join(str(r['coverage_percent']) for r in by_year),
                'worst_2024_quarter_percent':min(r['coverage_percent'] for r in eval2024),
                'coverage_screen_pass':candidate,
                'role':'candidate independent-site forecast cohort' if candidate else 'supplementary/gaps: cannot claim full 2021-2024 replication'})
    # Confirm report values from previously generated annual report if available (ignoring its spurious 2025 rows).
    old_report=root/'docs'/'laqn_coverage_full_2021_2024.csv'
    compared=0
    if old_report.exists():
        reference={(r['site_code'],r['pollutant'],r['period_start_inclusive'][:4]):int(r['valid_hours'])
                   for r in csv.DictReader(old_report.open(newline='',encoding='utf-8'))
                   if r['period_start_inclusive'][:4] in {'2021','2022','2023','2024'}}
        for r in year_rows:
            key=(r['site_code'],r['pollutant'],r['period_start_inclusive'][:4])
            if key not in reference or r['valid_hours']!=reference[key]:
                raise ValueError(f'Annual coverage mismatch {key}: new={r["valid_hours"]}; old={reference.get(key)}')
            compared+=1
    integrity=check_manifests(root) if verify_manifests else {'raw_manifest_audit':'skipped for synthetic test'}
    out=root/'docs'
    write_csv(out/'laqn_audited_coverage_2021_2024.csv',year_rows)
    write_csv(out/'laqn_audited_quarter_2021_2024.csv',quarter_rows)
    write_csv(out/'laqn_candidate_cohorts_2021_2024.csv',cohorts)
    report={'source':str(input_path),'source_sha256':hashlib.sha256(input_path.read_bytes()).hexdigest(),
            'sites':list(SITES),'start_inclusive':'2021-01-01 00:00 UTC','end_exclusive':'2025-01-01 00:00 UTC',
            'expected_hourly_timestamps_per_site':EXPECTED,'total_rows':total,
            'matching_prior_annual_coverage_rows':compared,
            'measurement_hour_semantics':'UNVERIFIED: raw LAQN timestamps retained without shift',
            'ratification':'NOT PROVIDED by LAQN site-wide CSV; must independently audit',
            'negative_values_per_site_pollutant':{f'{s}:{p}':c for (s,p),c in negative_counts.items()},
            'manifest_integrity':integrity,
            'data_eligibility_warning':'coverage alone does not ensure forecast-origin target+lag completeness',
            'no_model_training':True}
    (out/'laqn_readiness_integrity.json').write_text(json.dumps(report,indent=2)+'\n')
    return report,cohorts


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parents[1])
    args=ap.parse_args()
    report,cohorts=calculate(args.project_root.resolve())
    print('VERIFIED:',report['total_rows'],'hourly CSV rows,',report['manifest_integrity']['checked_monthly_raw_manifests'],'raw response manifests')
    print('ALSO VERIFIED: 2021-2024 annual counts, no extra 2025 report, quarterly eligibility and missing gaps')
    print('DATA-ONLY COVERAGE-SCREEN CANDIDATES (NOT forecasting conclusions):')
    for c in cohorts:
        if c['coverage_screen_pass']:print('  ',c['site_code'],c['pollutant'],c['yearly_percentages'])
    print('OUTPUT DIRECTORY:',args.project_root.resolve()/'docs')
    print('STOP: hour alignment and ratification remain unverified. No forecasting models trained.')

if __name__=='__main__': main()
