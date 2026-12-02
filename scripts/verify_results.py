"""Verify saved predictions and reproduce MAEs without fitting or external packages."""
from pathlib import Path
import argparse,csv,gzip,hashlib,json,math
ROOT=Path(__file__).resolve().parents[1]
MODELS=('HC','CW','HCW')
def records(path):
 opener=gzip.open if path.suffix=='.gz' else open
 with opener(path,'rt',newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
def load_predictions(path):
 rows=records(path);out={}
 for r in rows:
  key=r['issue_utc']
  if key in out:raise ValueError('Duplicate evaluation origin')
  vals={k:float(r[k]) for k in ('actual',)+MODELS}
  if not all(math.isfinite(v) for v in vals.values()):raise ValueError('Nonfinite or unmatched forecast')
  out[key]=vals
 if not out:raise ValueError('Empty forecast cohort')
 return out

def mae(rows,m):return math.fsum(abs(r['actual']-r[m]) for r in rows)/len(rows)
def close(a,b):
 if not math.isclose(float(a),float(b),rel_tol=0,abs_tol=1e-9):raise AssertionError(f'Numerical mismatch: {a} != {b}')
def verify():
 table=records(ROOT/'results/ISRC_six_site_MAE_verified.csv');assert len(table)==30
 assert {(r['site_code'],int(r['horizon_h'])) for r in table}=={(s,h) for s in ['MY1','KC1','PLYM','TRAN','DERR','SOUT'] for h in [1,3,6,12,24]}
 frames={};computed=[]
 for row in table:
  s=row['site_code'];h=int(row['horizon_h']);w=load_predictions(ROOT/row['processed_file']);frames[s,h]=w
  assert len(w)==int(row['n_matched']);assert all(k.startswith(row['evaluation_year']+'-') for k in w)
  assert row['seed']=='42' and row['algorithm']=='RandomForestRegressor' and row['metric_units']=='ug/m3'
  got={m:mae(list(w.values()),m) for m in MODELS}
  for m in MODELS:close(got[m],row[m+'_MAE'])
  close(got['HC']-got['HCW'],row['weather_gain_HC_minus_HCW'])
  computed.append({**row,**{m+'_MAE':got[m] for m in MODELS},'weather_gain_HC_minus_HCW':got['HC']-got['HCW']})
 for row in records(ROOT/'results/cohort_comparison.csv'):
  s=row['site_code'];h=int(row['horizon_h']);ix=set.intersection(*(set(frames[s,j]) for j in [1,3,6,12,24]));assert len(ix)==int(row['n_common_five_horizons'])
  w=[frames[s,h][i] for i in sorted(ix)];gain=mae(w,'HC')-mae(w,'HCW');close(gain,row['reported_common_horizon_gain'])
 # Compare directly with the original saved metric tables, not only the new CSV.
 refs=[records(ROOT/'data/reference/revision_v4/results/new_model_metrics.csv'),records(ROOT/'data/reference/extension_v6/results/model_metrics.csv')]
 for row in computed:
  s=row['site_code'];h=row['horizon_h']
  for m in MODELS:
   if s in ['MY1','KC1']:
    match=[x for x in refs[0] if x['stage']=='factorial' and x['case']==s+'_'+row['evaluation_year'] and x['horizon']==h and x['model']==m];col='MAE'
   else:match=[x for x in refs[1] if x['site']==s and x['horizon']==h and x['model']=='RF_'+m];col='mae'
   assert len(match)==1;assert match[0]['n']==row['n_matched'];close(match[0][col],row[m+'_MAE'])
 # Hash manifest covers every proposed public file except itself.
 manifest=ROOT/'PUBLIC_FILE_MANIFEST.csv'
 if manifest.exists():
  inventory=records(manifest);expected={r['path'] for r in inventory}|{'PUBLIC_FILE_MANIFEST.csv'}
  actual={str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts and '.git' not in p.parts}
  assert actual==expected,{'missing':sorted(expected-actual),'unlisted':sorted(actual-expected)}
  for r in inventory:assert hashlib.sha256((ROOT/r['path']).read_bytes()).hexdigest()==r['sha256'],r['path']
 return computed
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path);a=parser.parse_args();rows=verify()
 if a.output:
  if a.output.exists():raise SystemExit('Refusing to overwrite existing output')
  with a.output.open('w',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 print(json.dumps({'status':'PASS','site_horizon_rows':len(rows),'matched_prediction_rows':sum(int(r['n_matched']) for r in rows),'algorithm':'RF seed 42','retrained':False,'tolerance':1e-9}))
