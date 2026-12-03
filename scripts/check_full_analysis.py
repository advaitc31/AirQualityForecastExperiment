"""Check recalculated outputs against archived results and the Nov 28 manuscript.

Numeric archive tolerance is 1e-8 absolute, 1e-9 relative; manuscript rounding
tolerance is 0.0005. Missing outputs are NOT REPRODUCIBLE, never a passing check.
"""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args();out=a.output
 checks=[]
 def check(label,got,expected,tolerance=.000500001):
  good=bool(np.isfinite(got) and abs(got-expected)<=tolerance)
  checks.append(dict(check=label,status='PASS' if good else 'FAIL',computed=float(got),expected=float(expected),tolerance=tolerance))
 # Compare whole numerical tables, including every block sensitivity and correction.
 archive=[]
 for relative in json.loads((ROOT/'docs/EXPECTED_ANALYSIS_OUTPUTS.json').read_text()):
  rel=Path(relative);ref=ROOT/'data/analysis_reference'/rel;new=out/rel
  if not new.exists():
   archive.append(dict(output=str(rel),status='NOT REPRODUCIBLE',rows=0,numeric_cells=0,max_absolute_error=None,detail='Required output missing'))
   continue
  try:
   expected=pd.read_csv(ref);got=pd.read_csv(new)
   assert list(expected.columns)==list(got.columns),'column mismatch'
   assert expected.shape==got.shape,f'shape {got.shape} vs {expected.shape}'
   numeric=expected.select_dtypes(include=np.number).columns
   keys=[c for c in expected if c not in numeric]
   # Stable ordering within keys preserves the original block/horizon loop order.
   if keys:expected=expected.sort_values(keys,kind='stable').reset_index(drop=True);got=got.sort_values(keys,kind='stable').reset_index(drop=True)
   for col in expected:
    if col in numeric:np.testing.assert_allclose(got[col],expected[col],atol=1e-8,rtol=1e-9,equal_nan=True,err_msg=col)
    else:assert got[col].fillna('').equals(expected[col].fillna('')),col
   diff=np.abs(got[numeric].to_numpy()-expected[numeric].to_numpy());finite=diff[np.isfinite(diff)]
   archive.append(dict(output=str(rel),status='PASS',rows=len(got),numeric_cells=len(got)*len(numeric),max_absolute_error=float(finite.max()) if len(finite) else 0,detail=''))
  except Exception as e:archive.append(dict(output=str(rel),status='FAIL',rows=0,numeric_cells=0,max_absolute_error=None,detail=str(e)[:1200]))
 def read(path):return pd.read_csv(out/path)
 def one(d,q):
  z=d.query(q);assert len(z)==1,(q,len(z));return z.iloc[0]
 def values(label,row,columns,expected):
  for c,e in zip(columns,expected):check(label+' / '+c,float(row[c]),e)
 d=read('source_coverage.csv');check('2.1 MY1 hourly timestamps',one(d,"site=='MY1'").n_hours,35064,0)
 r=one(d,"site=='KC1'");check('2.1 KC1 2025 hourly timestamps',r.n_hours,8760,0);check('2.1 KC1 observed ozone',r.observed_ozone,8535,0);check('2.1 KC1 coverage percent',100*r.observed_ozone/r.n_hours,97.4,.05000001)
 d=read('extension_v6/data/site_selection.csv');check('2.1 selected four sites',int(set(d[d.selected].site_id)=={'PLYM','TRAN','DERR','SOUT'}),1,0)
 d=read('results/development_predictions_revised_effects.csv')
 check('3.1 development comparisons',len(d),160,0);check('3.1 negative development gains',(d.MAE_improvement<0).sum(),14,0)
 z=d.query("pollutant=='o3' and horizon==12").MAE_improvement
 check('3.1 development ozone minimum',z.min(),-.190);check('3.1 development ozone maximum',z.max(),2.745)
 d=read('results/holdout_predictions_revised_horizon_contrasts.csv')
 for pol,n,v,lo,hi in [('pm25',7144,.083,-.101,.254),('pm10',6895,.056,-.272,.298),('o3',7724,.647,.152,1.192),('no2',7514,-.297,-.739,.132)]:
  r=one(d,f"pollutant=='{pol}' and horizon==12 and scheme=='fixed_pre2024_all'")
  values('Table 2 MY1 '+pol,r,['n_matched_origins','additional_weather_gain','family_4_ci_7d_low','family_4_ci_7d_high'],[n,v,lo,hi])
 d=read('KC1_primary.csv')
 for year,n,v,lo,hi in [(2024,7679,.397,-.146,.872),(2025,8175,.746,.268,1.217)]:
  r=one(d,f"year=={year} and pollutant=='o3'");values('Table 2 KC1 '+str(year),r,['n','estimate','ci7_low','ci7_high'],[n,v,lo,hi])
  # Check the original KC1 result files as well as manuscript rounding.
  name='replication_phase1_kc1_2024_contrasts.csv' if year==2024 else 'validation_2025_contrasts.csv'
  ref=pd.read_csv(ROOT/'data/analysis_reference/extension_v3/results'/name)
  q="pollutant=='o3' and type=='12_minus_1_matched_origin' and feature=='rich'" if year==2024 else "site=='KC1' and pollutant=='o3' and kind=='12h_minus_1h_matched_origin' and weather=='rich'"
  original=one(ref,q)
  # The 2024 original table used pollution-hour starts. The manuscript uses
  # the later audit's issue-hour correction, so its interval is intentionally different.
  for col in (['estimate'] if year==2024 else ['estimate','ci7_low','ci7_high','ci3_low','ci3_high','ci14_low','ci14_high']):check('KC1 archived '+str(year)+' '+col,r[col],original[col],1e-8)
  if year==2024:
   audit=json.loads((ROOT/'data/analysis_reference/extension_v3/results/replication_phase1_independent_audit.json').read_text())
   z=next(x for x in audit['primary_and_no2'] if x['pollutant']=='o3')
   for col,v in zip(['ci7_low','ci7_high'],z['corrected_issue_day_ci_95']):check('KC1 corrected issue-clock audit '+col,r[col],v,1e-8)
 d=read('revision_v4/results/common_horizon_contrasts.csv')
 for case,value in [('MY1_2024',4.292),('KC1_2024',-.136),('KC1_2025',1.960)]:
  q=f"case=='{case}' and pollutant=='o3' and setting in ['fixed_pre2024_all','original'] and kind=='percentage_points'"
  r=one(d,q+' and horizon==12');check('3.1 proportional '+case,r.estimate,value)
  check('3.1 proportional significance '+case,int(r.low>0 or r.high<0),int(case=='MY1_2024'),0)
  r=one(d,q+' and horizon==24');check('3.1 24h includes zero '+case,int(r.low<=0<=r.high),1,0)
 d=read('extension_v6/results/primary_contrasts.csv')
 targets={'RF':[(1.078,.414,1.740),(.343,-.121,.765),(.305,-.095,.711),(1.025,.532,1.526),(.688,.409,.961)],'Ridge':[(.189,-.306,.690),(-.053,-.398,.252),(.076,-.186,.335),(-.074,-.292,.151),(.035,-.155,.220)]}
 for model,rows in targets.items():
  for site,target in zip(['PLYM','TRAN','DERR','SOUT','Equal_site_mean'],rows):
   cols=['effect','ci_low','ci_high'] if site=='Equal_site_mean' else ['effect','family_low','family_high']
   values('Table 3 '+model+' '+site,one(d,f"model=='{model}' and site=='{site}' and block_days==7"),cols,target)
 d=read('extension_v7/results/primary_contrasts.csv')
 for year,model,v,significant in [(2025,'HGB',.838,1),(2024,'RF',.690,1),(2024,'HGB',.938,1),(2024,'Ridge',.122,0)]:
  r=one(d,f"year=={year} and model=='{model}' and site=='Equal_site_mean' and block_days==7")
  check(f'3.2 pooled {year} {model}',r.effect,v);check(f'3.2 pooled adjusted positive {year} {model}',int(r.family_low>0),significant,0)
  if year==2025:values('3.2 HGB interval',r,['family_low','family_high'],[.494,1.182])
 d=read('extension_v7/results/seed_effects.csv').query("metric=='horizon_contrast'")
 check('3.2 positive site-seed contrasts',(d.effect>0).sum(),40,0);check('3.2 site-seed count',len(d),40,0)
 old=read('extension_v6/results/common_horizon_effects.csv');new=read('extension_v7/results/common_horizon_effects.csv')
 for model,d,vals in [('RF',old,[8203,15.037,14.086,13.853,.950,.217,1.693]),('HGB',new.query('year==2025'),[8203,14.983,13.817,13.527,1.166,.256,2.034])]:
  r=one(d,f"model=='{model}' and site=='SOUT' and horizon==12 and metric=='dominance'")
  values('Table 4 '+model,r,['n','mae_HC','mae_CW','mae_HCW','effect','family_low','family_high'],vals)
 check('3.3 RF positive dominance count',len(old.query("model=='RF' and metric=='dominance' and family_low>0")),1,0)
 check('3.3 RF Southampton 1h dominance',one(old,"model=='RF' and site=='SOUT' and horizon==1 and metric=='dominance'").effect,-5.031)
 z=new.query("metric=='dominance' and family_low>0")
 check('3.3 HGB positive dominance count',len(z),2,0)
 check('3.3 HGB positive dominance locations',int(set(zip(z.year,z.model,z.site,z.horizon))=={(2025,'HGB','SOUT',6),(2025,'HGB','SOUT',12)}),1,0)
 check('3.3 2024 Southampton positive dominance count',len(new.query("year==2024 and site=='SOUT' and metric=='dominance' and family_low>0")),0,0)
 d=read('revision_v4/results/new_model_contrasts.csv')
 for case,base,delay in [('MY1_2024',.521,-.079),('KC1_2024',.461,-.110),('KC1_2025',.632,-.456)]:
  for setting,value in [('0',base),('3',delay)]:check('3.3 delay '+case+' '+setting,one(d,f"stage=='latency' and case=='{case}' and setting=='{setting}'").estimate,value)
 d=read('revision_v4/results/latency_interactions.csv');check('3.3 negative adjusted delay changes',(d.high<0).sum(),6,0)
 d=read('extension_v8/results/pooled_slopes.csv')
 for year,value in [(2024,.016),(2025,.076)]:check('3.3 autocorrelation RF '+str(year),one(d,f"year=={year} and model=='RF' and block_days==28").effect,value)
 z=d.query('block_days==28');check('3.3 autocorrelation adjusted intervals crossing zero',((z.family_low<=0)&(z.family_high>=0)).sum(),6,0)
 d=read('revision_v4/results/episode_metrics.csv')
 annual=read('results/holdout_predictions_revised_annual_effects.csv')
 check('3.3 MY1 ozone 12h overall gain',one(annual,"pollutant=='o3' and horizon==12 and scheme=='fixed_pre2024_all'").MAE_improvement,.702)
 for kind,value in [('high_target',.216),('large_change',2.093)]:check('3.3 ozone episode '+kind,one(d,f"pollutant=='o3' and horizon==12 and setting=='fixed_pre2024_all' and kind=='{kind}' and subset=='episode'").estimate,value)
 d=read('revision_v4/results/episode_interactions.csv');r=one(d,"pollutant=='o3' and horizon==12 and setting=='fixed_pre2024_all' and kind=='large_change'")
 check('3.3 large-change interaction includes zero',int(r.low<=0<=r.high),1,0)
 d=read('revision_v4/results/interpolation_effects.csv');check('3.3 interpolation intervals include zero',((d.low<=0)&(d.high>=0)).sum(),4,0)
 d=read('extension_v3/results/weather_source_comparison/paired_contrasts.csv').query("model_a=='HEATHROW' and model_b=='ERA5_BASIC_END'")
 # Manuscript specifically describes richer ERA5 versus Heathrow: derive from annual MAEs.
 d=read('extension_v3/results/weather_source_comparison/annual_metrics.csv').pivot(index=['pollutant','horizon_h'],columns='model',values='MAE')
 gain=d.HEATHROW-d.ERA5_RICH_END
 check('3.3 richer weather helps some ozone',int((gain.loc['o3']>0).any()),1,0)
 check('3.3 richer weather worsens some NO2',int((gain.loc['no2']<0).any()),1,0)
 pd.DataFrame(archive).to_csv(out/'archive_comparison.csv',index=False)
 pd.DataFrame(checks).to_csv(out/'manuscript_checks.csv',index=False)
 tables=out/'manuscript_tables';tables.mkdir(exist_ok=True)
 primary=read('results/holdout_predictions_revised_horizon_contrasts.csv').query("horizon==12 and scheme=='fixed_pre2024_all'")
 table2=pd.DataFrame({'evaluation':'MY1 2024','pollutant':primary.pollutant,'n':primary.n_matched_origins,'effect':primary.additional_weather_gain,'low':primary.family_4_ci_7d_low,'high':primary.family_4_ci_7d_high})
 kc=read('KC1_primary.csv').query("pollutant=='o3'");kc=pd.DataFrame({'evaluation':'KC1 '+kc.year.astype(str),'pollutant':kc.pollutant,'n':kc.n,'effect':kc.estimate,'low':kc.ci7_low,'high':kc.ci7_high})
 pd.concat([table2,kc]).to_csv(tables/'Table_2.csv',index=False)
 read('extension_v6/results/primary_contrasts.csv').query('block_days==7').to_csv(tables/'Table_3.csv',index=False)
 rf=read('extension_v6/results/common_horizon_effects.csv').query("model=='RF' and site=='SOUT' and horizon==12 and metric=='dominance'")
 hgb=read('extension_v7/results/common_horizon_effects.csv').query("year==2025 and model=='HGB' and site=='SOUT' and horizon==12 and metric=='dominance'")
 pd.concat([rf,hgb]).to_csv(tables/'Table_4.csv',index=False)
 summary=dict(archive_tables=len(archive),archive_failures=sum(r['status']!='PASS' for r in archive),manuscript_checks=len(checks),manuscript_failures=sum(r['status']!='PASS' for r in checks))
 (out/'verification_summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
 if summary['archive_failures'] or summary['manuscript_failures']:raise SystemExit(1)

if __name__=='__main__':main()
