"""Recalculate statistics from preserved forecasts, without fitting forecast models.

Original numerical function bodies are loaded explicitly from research_code.
Only path/import/lock adapters are supplied here. Outputs must be outside the repo.
"""
from pathlib import Path
import argparse, ast, functools, hashlib, json, math, os, shutil, gzip, sys, types, runpy
import numpy as np
import pandas as pd
from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error
from threadpoolctl import threadpool_limits

ROOT=Path(__file__).resolve().parents[1]
SITES=['PLYM','TRAN','DERR','SOUT']; HS=[1,3,6,12,24]

def functions(relative,names=None,**variables):
    path=ROOT/'research_code'/relative
    tree=ast.parse(path.read_text())
    nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and (names is None or n.name in names)]
    env=dict(np=np,pd=pd,Path=Path,functools=functools,math=math,json=json,hashlib=hashlib,
             r2_score=r2_score,mean_absolute_error=mean_absolute_error,mean_squared_error=mean_squared_error)
    env.update(variables)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),env)
    return types.SimpleNamespace(**env),env

def verify_inputs():
    rows=json.loads((ROOT/'data/analysis/SOURCE_MANIFEST.json').read_text())
    for row in rows:
        assert hashlib.sha256((ROOT/row['public_file']).read_bytes()).hexdigest()==row['public_sha256'],row['public_file']

def stage(out):
    verify_inputs()
    for src in (ROOT/'data/analysis').rglob('*.csv.gz'):
        rel=src.relative_to(ROOT/'data/analysis');target=out/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        if src.name.startswith(('pred_','rows_')):shutil.copyfile(src,target)
        else:
            target=target.with_suffix('')
            with gzip.open(src,'rb') as f,target.open('wb') as g:shutil.copyfileobj(f,g)
    for directory in ['extension_v6','extension_v7','extension_v8','revision_v4']:
        (out/directory/'results').mkdir(parents=True,exist_ok=True)

def geographic(out):
    v6,_=functions('extension_v6/src/analyze.py',P=out/'extension_v6',sites=lambda:SITES,HORIZONS=HS,
        verify=verify_inputs,DAYS=pd.date_range('2025-01-01','2026-01-01',freq='D',inclusive='left',tz='UTC'))
    v6.analyze()
    v7,_=functions('extension_v7/src/analyze.py',P=out/'extension_v7',OLD=out/'extension_v6',SITES=SITES,HORIZONS=HS,
        verify=verify_inputs,EXPERIMENTS=[(2025,'HGB'),(2024,'RF'),(2024,'Ridge'),(2024,'HGB')])
    v7.analyze()

def coverage(out):
    # Reuse original geographic selection logic; omit only the lock-file writer,
    # which would incorrectly claim a new preregistration and require raw RData.
    name='extension_v6/src/select_sites.py';path=ROOT/'research_code'/name
    tree=ast.parse(path.read_text());nodes=[]
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='files' for t in node.targets):break
        nodes.append(node)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),{'__file__':str(out/name)})
    name='extension_v6/src/coverage.py'
    exec(compile((ROOT/'research_code'/name).read_text(),name,'exec'),{'__file__':str(out/name)})
    kc=pd.read_csv(out/'KC1_2025_observations.csv');my=pd.read_csv(out/'MY1_observations.csv')
    assert not kc.pollution_hour_start_utc.duplicated().any()
    pd.DataFrame([dict(site='MY1',year_range='2021-2024',n_hours=len(my),observed_ozone=int(my.o3.notna().sum())),
                  dict(site='KC1',year_range='2025',n_hours=len(kc),observed_ozone=int(kc.o3.notna().sum()))]).to_csv(out/'source_coverage.csv',index=False)

def london(out):
    # Execute the original primary 2000-draw script, retaining its origin clock and seeds.
    shutil.copytree(ROOT/'research_code/src',out/'src',dirs_exist_ok=True)
    shutil.copyfile(ROOT/'research_code/config.yaml',out/'config.yaml')
    oldcwd=Path.cwd();oldargv=sys.argv[:];sys.path.insert(0,str(out))
    protocol=types.ModuleType('src.protocol');protocol.verify_lock=verify_inputs
    sys.modules['src.protocol']=protocol
    try:
        os.chdir(out)
        for name,annual in [('development_predictions.csv',False),('holdout_predictions.csv',True)]:
            sys.argv=['src.analyze','results/'+name]+(['--annual'] if annual else [])
            runpy.run_module('src.analyze',run_name='__main__')
    finally:os.chdir(oldcwd);sys.argv=oldargv;sys.path.pop(0)
    # Original KC1 primary bootstrap (seed 42, 2000 draws); no refitting.
    phase,_=functions('extension_v3/src/extension_replication_phase1.py',['circular_day_block_ci'])
    year25,_=functions('extension_v3/src/validate_2025_extension.py',['bootstrap_ci'])
    rows=[]
    for year,name in [(2024,'replication_phase1_kc1_2024_predictions.csv'),(2025,'validation_2025_predictions.csv')]:
        d=pd.read_csv(out/'extension_v3/results'/name,parse_dates=['assumed_retrospective_issue_utc'])
        for pol,g in d[d.site_code=='KC1'].groupby('pollutant'):
            gains={}
            for h,x in g.groupby('horizon_h'):
                w=x.pivot(index='assumed_retrospective_issue_utc',columns='model',values='prediction')
                assert x.groupby('assumed_retrospective_issue_utc').actual.nunique().max()==1
                y=x.groupby('assumed_retrospective_issue_utc').actual.first().reindex(w.index)
                gains[h]=(w.HC-y).abs()-(w.HC_ERA5_RICH-y).abs()
            z=(gains[12]-gains[1]).dropna();r=dict(year=year,pollutant=pol,n=len(z),estimate=z.mean())
            for block in [3,7,14]:
                ci=phase.circular_day_block_ci(z.index,z,block) if year==2024 else year25.bootstrap_ci(z.index,z,days=block)
                r[f'ci{block}_low'],r[f'ci{block}_high']=ci
            rows.append(r)
    pd.DataFrame(rows).to_csv(out/'KC1_primary.csv',index=False)

def robustness(out):
    # No raw-weather/training dependency is needed for saved-forecast summaries.
    ex=types.SimpleNamespace(HORIZONS=HS)
    a,env=functions('revision_v4/src/analyze.py',ROOT=out,OUT=out/'revision_v4/results',SEED=20261102,ex=ex)
    # Only remove the separately scoped raw-data persistence benchmark from this function.
    path=ROOT/'research_code/revision_v4/src/analyze.py';tree=ast.parse(path.read_text())
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='summarize_original')
    class RemoveRawBenchmark(ast.NodeTransformer):
        def visit_Assign(self,n):
            if any(isinstance(t,ast.Name) and t.id=='cases' for t in n.targets):return None
            return self.generic_visit(n)
        def visit_If(self,n):
            if ast.unparse(n.test).startswith("pol == 'o3' and setting in"):return None
            return self.generic_visit(n)
    node=RemoveRawBenchmark().visit(node);ast.fix_missing_locations(node)
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),env)
    env['summarize_original']();a.models()
    # Episode thresholds use the same observed AURN grid and QC, without weather data.
    raw=pd.read_csv(out/'MY1_observations.csv',parse_dates=['timestamp']).set_index('timestamp')
    raw=raw.reindex(pd.date_range('2021-01-01','2024-12-31 23:00',freq='h',tz='UTC',name='timestamp'))
    for col,hi in [('pm25',500),('pm10',600),('o3',300),('no2',400)]:
        raw[col]=pd.to_numeric(raw[col],errors='coerce');raw.loc[~raw[col].between(0,hi),col]=np.nan
    ex.core=types.SimpleNamespace(load_raw=lambda path:(raw,None));a.episodes()
    # These original scripts only calculate paired inference; importing fitting modules is bypassed.
    module=types.ModuleType('analyze');module.__dict__.update(env);sys.modules['analyze']=module
    for name in ['latency_interactions.py','interpolation_summary.py']:
        runpy.run_path(str(ROOT/'research_code/revision_v4/src'/name),run_name='analysis_only')
    a.weights.cache_clear()

def weather(out):
    path=ROOT/'research_code/extension_v3/src/compare_weather_sources.py'
    constants={}
    for n in ast.parse(path.read_text()).body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ['MODELS','COMPARE','POLLUTANTS','BLOCK_DAYS','BOOT_DRAWS']:
            constants[n.targets[0].id]=ast.literal_eval(n.value)
    a,_=functions('extension_v3/src/compare_weather_sources.py',['score','summarise'],**constants)
    directory=out/'extension_v3/results/weather_source_comparison'
    d=pd.read_csv(directory/'predictions.csv',parse_dates=['issue_utc'])
    for name,frame in zip(['annual_metrics','quarterly_metrics','paired_contrasts'],a.summarise(d)):frame.to_csv(directory/(name+'.csv'),index=False)

def autocorrelation(out):
    prev,_=functions('extension_v7/src/analyze.py',['days','weights'])
    a,_=functions('extension_v8/src/study_persistence.py',['moments','boot_slopes'],previous=prev)
    cells=[];pooled=[]
    for year in [2024,2025]:
        sufficient=[];effects=[]
        for site in SITES:
            for h in HS:
                d=pd.read_csv(out/f'extension_v8/results/rows_{year}_{site}_{h}.csv.gz',parse_dates=['issue']).set_index('issue')
                x=d.drop(columns=['rho','pair_n','gain_RF','gain_Ridge','gain_HGB']);y=d[['gain_RF','gain_Ridge','gain_HGB']].to_numpy()
                arr=x.to_numpy();full=np.linalg.lstsq(arr,y,rcond=None)[0][1]
                raw=np.linalg.lstsq(arr[:,:2],y,rcond=None)[0][1];season=np.linalg.lstsq(arr[:,:-2],y,rcond=None)[0][1]
                sufficient.append(a.moments(x,y,year));effects.append(full)
                for k,m in enumerate(['RF','Ridge','HGB']):cells.append(dict(year=year,site=site,horizon=h,model=m,n=len(x),adjusted_slope=full[k],calendar_slope=season[k],unadjusted_slope=raw[k]))
        for block in [7,14,28,56]:
            w=prev.weights(year,block,draws=20000,seed=20261104);draws=np.zeros((20000,3))
            for xx,xy in sufficient:draws+=a.boot_slopes(xx,xy,w)/len(sufficient)
            for k,m in enumerate(['RF','Ridge','HGB']):
                lo,hi=np.quantile(draws[:,k],[.025,.975]);al,ah=np.quantile(draws[:,k],[.025/6,1-.025/6])
                pooled.append(dict(year=year,model=m,block_days=block,cells=len(sufficient),effect=np.mean(effects,axis=0)[k],ci_low=lo,ci_high=hi,family_n=6,family_low=al,family_high=ah,draws=20000))
            print('AUTOCORRELATION',year,block,flush=True)
    for name,rows in [('cell_slopes',cells),('pooled_slopes',pooled)]:pd.DataFrame(rows).to_csv(out/f'extension_v8/results/{name}.csv',index=False)

def figures(out):
    for directory in ['revision_v4','extension_v6','extension_v7']:
        script=out/directory/'src/make_figures.py';script.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/'research_code'/directory/'src/make_figures.py',script)
        runpy.run_path(str(script),run_name='__main__')

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--stage',choices=['all','stage','coverage','london','geographic','robustness','weather','autocorrelation','figures'],default='all');args=p.parse_args()
    out=args.output.resolve()
    if out==ROOT or ROOT in out.parents:raise SystemExit('Outputs must be outside repository')
    if args.stage in ['all','stage']:
        if out.exists():raise SystemExit('Refusing to overwrite output directory')
        out.mkdir(parents=True);stage(out)
    else:verify_inputs()
    with threadpool_limits(limits=2):
        for name in ['coverage','london','geographic','robustness','weather','autocorrelation','figures']:
            if args.stage in ['all',name]:print('RUN',name,flush=True);globals()[name](out)
    print('Analysis completed; run check_full_analysis.py to compare with archived outputs.')

if __name__=='__main__':main()
