"""Extract saved analysis inputs, never train models or modify the source archive.

Usage: python scripts/prepare_full_analysis.py /path/to/original/archive
Refuses to replace existing extracted inputs. Public outputs contain measurements,
predictions and derived analysis rows, not raw weather responses or credentials.
"""
from pathlib import Path
import argparse, hashlib, json, gzip, shutil, csv, io
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser(); p.add_argument('archive', type=Path); args=p.parse_args()
    archive=args.archive.resolve(); dest=ROOT/'data/analysis'
    if (dest/'SOURCE_MANIFEST.json').exists(): raise SystemExit('Extraction already exists')
    entries=[]
    patterns=['results/holdout_predictions.csv','results/development_predictions.csv',
      'extension_v3/results/replication_phase1_kc1_2024_predictions.csv',
      'extension_v3/results/validation_2025_predictions.csv',
      'extension_v3/results/weather_source_comparison/predictions.csv',
      'revision_v4/results/grid_*_*.csv','revision_v4/results/factorial_*_*.csv',
      'revision_v4/results/latency_*_*.csv','revision_v4/results/interpolation_*.csv',
      'extension_v6/results/pred_*.csv.gz','extension_v7/results/pred_*.csv.gz',
      'extension_v8/results/rows_*.csv.gz','extension_v6/data/*_air.csv',
      'extension_v6/data/raw/AURN_metadata.csv']
    for pattern in patterns:
      for src in sorted(archive.glob(pattern)):
        if src.name in ['interpolation_effects.csv','latency_interactions.csv']: continue
        rel=src.relative_to(archive); target=dest/rel
        if src.suffix!='.gz': target=target.with_suffix(target.suffix+'.gz')
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists(): raise FileExistsError(target)
        # Compress verbatim CSV bytes, preserving precision, order and all cohort metadata.
        transformation='verbatim gzip' if src.suffix=='.gz' else 'lossless gzip'
        if src.name in ['replication_phase1_kc1_2024_predictions.csv','validation_2025_predictions.csv']:
          with src.open(newline='') as f,target.open('wb') as raw,gzip.GzipFile(fileobj=raw,mode='wb',mtime=0,filename='') as gz,io.TextIOWrapper(gz,newline='') as out:
            reader=csv.DictReader(f);writer=csv.DictWriter(out,fieldnames=reader.fieldnames);writer.writeheader()
            writer.writerows(row for row in reader if row['site_code']=='KC1' and row['model'] in ['HC','HC_ERA5_RICH'])
          transformation='KC1 HC and HC_ERA5_RICH only; numeric strings unchanged; gzip'
        elif src.suffix=='.gz': shutil.copyfile(src,target)
        else:
          with src.open('rb') as f, target.open('wb') as raw, gzip.GzipFile(fileobj=raw,mode='wb',mtime=0,filename='') as out:
            shutil.copyfileobj(f,out)
        entries.append(dict(source=str(rel),source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
          public_file=str(target.relative_to(ROOT)),public_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),transformation=transformation))
    # Minimal observed AURN inputs for episode thresholds; no weather columns.
    src=archive/'data/raw/london_heathrow_data.csv'
    d=pd.read_csv(src,usecols=['timestamp','pm25','pm10','o3','no2'])
    target=dest/'MY1_observations.csv.gz';d.to_csv(target,index=False,compression={'method':'gzip','mtime':0})
    entries.append(dict(source=str(src.relative_to(archive)),source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),public_file=str(target.relative_to(ROOT)),public_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),transformation='timestamp and four AURN pollutants only; QC applied by reproduction'))
    src=archive/'extension_v3/data/derived/extension_timebase_2021_2025_v1.csv'
    d=pd.read_csv(src,usecols=['site_code','pollution_hour_start_utc','o3'])
    d=d[(d.site_code=='KC1')&d.pollution_hour_start_utc.str.startswith('2025')]
    target=dest/'KC1_2025_observations.csv.gz';d.to_csv(target,index=False,compression={'method':'gzip','mtime':0})
    entries.append(dict(source=str(src.relative_to(archive)),source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),public_file=str(target.relative_to(ROOT)),public_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),transformation='KC1 2025 pollutant-hour starts and ozone only; no weather fields'))
    # Reference outputs are comparison targets, never used to compute the new results.
    refs=['results/*revised*.csv','revision_v4/results/*.csv','extension_v6/results/*.csv',
      'extension_v7/results/*.csv','extension_v8/results/*.csv',
      'extension_v3/results/replication_phase1_kc1_2024_contrasts.csv',
      'extension_v3/results/validation_2025_contrasts.csv',
      'extension_v3/results/weather_source_comparison/*metrics.csv',
      'extension_v3/results/weather_source_comparison/paired_contrasts.csv',
      'extension_v3/results/replication_phase1_independent_audit.json',
      'extension_v6/data/candidate_sites.csv','extension_v6/data/eligible_metadata.csv',
      'extension_v6/data/site_selection.csv','extension_v6/data/quarterly_coverage.csv']
    for pattern in refs:
      for src in sorted(archive.glob(pattern)):
        if src.name.startswith(('pred_','grid_','factorial_MY','factorial_KC','latency_MY','latency_KC','interpolation_pm','interpolation_o3','interpolation_no2')):continue
        rel=src.relative_to(archive);target=ROOT/'data/analysis_reference'/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target)
    for rel in ['revision_v4/src/latency_interactions.py','revision_v4/src/interpolation_summary.py','latency_sensitivity.py']:
      target=ROOT/'research_code'/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(archive/rel,target)
    (dest/'SOURCE_MANIFEST.json').write_text(json.dumps(entries,indent=2)+'\n')
    print('Extracted',len(entries),'saved inputs; no models fitted')

if __name__=='__main__':main()
