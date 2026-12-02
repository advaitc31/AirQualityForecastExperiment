"""Paired, calendar-block robustness analyses from preserved forecast rows."""
from pathlib import Path
import sys,json,argparse,functools
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error,mean_squared_error,r2_score
sys.path.insert(0,str(Path(__file__).resolve().parent))
import experiments as ex
ROOT=ex.ROOT;OUT=ex.OUT
SEED=20261102

@functools.lru_cache(maxsize=24)
def weights(n,block,draws):
    rng=np.random.default_rng(SEED)
    starts=rng.integers(n,size=(draws,(n+block-1)//block))
    ix=(starts[:,:,None]+np.arange(block)).reshape(draws,-1)[:,:n]%n
    w=np.zeros((draws,n),dtype=np.int16)
    np.add.at(w,(np.arange(draws)[:,None],ix),1)
    return w.astype(float)

def distribution(frame,fn,block=7,draws=10000):
    """frame columns are additive hourly sufficient statistics; include counts."""
    daily=frame.resample('D').sum()
    w=weights(len(daily),block,draws)
    return np.asarray(fn(w@daily.to_numpy(float))),float(fn(frame.sum().to_numpy(float)))

def ci(vals,family=1):return np.quantile(vals,[.025/family,1-.025/family])

def mean_ci(s,block=7,draws=10000,family=1):
    f=pd.DataFrame({'s':s,'n':1.},index=s.index)
    b,v=distribution(f,lambda x:x[...,0]/x[...,1],block,draws)
    lo,hi=ci(b,family)
    return {'estimate':v,'low':lo,'high':hi,'n':len(s),'block':block,'draws':draws,'family':family}

def original():
    d=pd.read_csv(ROOT/'results/holdout_predictions.csv',parse_dates=['origin'])
    d['issue']=d.origin+pd.Timedelta(hours=1);d['case']='MY1_2024'
    d['setting']=d.scheme
    allp=[d[['case','pollutant','horizon','setting','issue','actual','prediction','model']]]
    for year,name in [(2024,'replication_phase1_kc1_2024_predictions.csv'),(2025,'validation_2025_predictions.csv')]:
        a=pd.read_csv(ROOT/'extension_v3/results'/name,parse_dates=['assumed_retrospective_issue_utc'])
        a=a[(a.site_code=='KC1')&a.model.isin(['HC','HC_ERA5_RICH'])].copy()
        a['case']=f'KC1_{year}';a['setting']='original';a['model']=a.model.replace({'HC_ERA5_RICH':'HCW'})
        a=a.rename(columns={'horizon_h':'horizon','assumed_retrospective_issue_utc':'issue'})
        allp.append(a[allp[0].columns])
    return pd.concat(allp,ignore_index=True)

def errors(d):
    if d.duplicated(['issue','model']).any():raise ValueError('Duplicate prediction')
    if d.groupby('issue').actual.nunique().max()!=1:raise ValueError('Unmatched truth')
    wide=d.pivot(index='issue',columns='model',values='prediction')
    y=d.groupby('issue').actual.first().reindex(wide.index)
    if wide.isna().any().any():raise ValueError('Unpaired models')
    return wide.sub(y,axis=0).abs(),wide,y

def summarize_original():
    p=original();out=[];norm=[];audit=[];acf=[];benchmark=[]
    cases=ex.load_cases()
    for (case,pol,setting),g in p.groupby(['case','pollutant','setting']):
        hs={h:errors(d)[0] for h,d in g.groupby('horizon')}
        common=hs[1].index
        for h in ex.HORIZONS:common=common.intersection(hs[h].index)
        for h,e in hs.items():
            z=e.loc[common];gain=z.HC-z.HCW
            r=mean_ci(gain);out.append(dict(case=case,pollutant=pol,setting=setting,horizon=h,HC_MAE=z.HC.mean(),HCW_MAE=z.HCW.mean(),percent_gain=100*gain.mean()/z.HC.mean(),**r))
            if h!=1:
                z1=hs[1].loc[common]
                f=pd.DataFrame({'a':z1.HC,'b':z1.HCW,'c':z.HC,'d':z.HCW,'n':1.},index=common)
                for kind,fn in [('absolute',lambda x:(x[...,2]-x[...,3]-x[...,0]+x[...,1])/x[...,4]),
                                  ('percentage_points',lambda x:100*((x[...,2]-x[...,3])/x[...,2]-(x[...,0]-x[...,1])/x[...,0]))]:
                    b,v=distribution(f,fn);lo,hi=ci(b,4)
                    norm.append(dict(case=case,pollutant=pol,setting=setting,horizon=h,kind=kind,n=len(f),estimate=v,low=lo,high=hi,family=4))
        pair=hs[1].join(hs[12],lsuffix='1',rsuffix='12',how='inner')
        delta=(pair.HC12-pair.HCW12)-(pair.HC1-pair.HCW1)
        family=4 if case=='MY1_2024' else 1
        for block in [3,7,14,28]:
            for draws in ([2000,10000] if block==7 else [10000]):
                audit.append(dict(case=case,pollutant=pol,setting=setting,clock='issue',**mean_ci(delta,block,draws,family)))
        if case=='MY1_2024':
            legacy=delta.copy();legacy.index-=pd.Timedelta(hours=1)
            audit.append(dict(case=case,pollutant=pol,setting=setting,clock='pollution_hour_start',**mean_ci(legacy,7,10000,4)))
        daily=delta.resample('D').mean()
        for lag in range(1,29):acf.append(dict(case=case,pollutant=pol,setting=setting,lag_days=lag,autocorrelation=daily.corr(daily.shift(lag)),n_day_pairs=int((daily.notna()&daily.shift(lag).notna()).sum())))
        if pol=='o3' and setting in ['fixed_pre2024_all','original']:
            for h,d in g.groupby('horizon'):
                e,w,y=errors(d);f,tr,te,_=cases[case][h]
                base=f.loc[te,['issue','persist','seasonal']].set_index('issue')
                both=w.join(base,how='inner').dropna();yy=y.loc[both.index]
                for model in both.columns:
                    err=yy-both[model]
                    benchmark.append(dict(case=case,horizon=h,model=model,n=len(both),MAE=err.abs().mean(),RMSE=np.sqrt((err**2).mean()),R2=r2_score(yy,both[model])))
    for name,rows in [('common_horizon_metrics.csv',out),('common_horizon_contrasts.csv',norm),('clock_block_audit.csv',audit),('daily_contrast_acf.csv',acf),('persistence_benchmarks.csv',benchmark)]:pd.DataFrame(rows).to_csv(OUT/name,index=False)
    print('Original summaries complete',flush=True)

def episodes():
    p=original();p=p[p.case=='MY1_2024'];raw,_=ex.core.load_raw(ROOT/'data/raw/london_heathrow_data.csv')
    rows=[];inter=[]
    for (pol,h,setting),g in p.groupby(['pollutant','horizon','setting']):
        err,w,y=errors(g);gain=err.HC-err.HCW
        end=pd.Timestamp('2024-01-01',tz='UTC');start=pd.Timestamp('2021-01-01' if setting=='fixed_pre2024_all' else '2023-01-01',tz='UTC')
        train=raw.loc[(raw.index>=start)&(raw.index<end),pol]
        high=float(train.quantile(.9));change=(train.shift(-h)-train).abs();jump=float(change.quantile(.9))
        origin=raw[pol].reindex(y.index-pd.Timedelta(hours=1)).to_numpy()
        for kind,mask,threshold in [('high_target',y>=high,high),('large_change',abs(y-origin)>=jump,jump)]:
            for subset,m in [('episode',mask),('complement',~mask)]:
                z=gain[m];rows.append(dict(pollutant=pol,horizon=h,setting=setting,kind=kind,subset=subset,threshold=threshold,HC_MAE=err.HC[m].mean(),HCW_MAE=err.HCW[m].mean(),**mean_ci(z)))
            f=pd.DataFrame({'s1':gain*mask,'n1':mask.astype(float),'s0':gain*(~mask),'n0':(~mask).astype(float)},index=gain.index)
            b,v=distribution(f,lambda x:x[...,0]/x[...,1]-x[...,2]/x[...,3]);lo,hi=ci(b,40)
            inter.append(dict(pollutant=pol,horizon=h,setting=setting,kind=kind,n_episode=int(mask.sum()),n_other=int((~mask).sum()),estimate=v,low=lo,high=hi,family=40))
    pd.DataFrame(rows).to_csv(OUT/'episode_metrics.csv',index=False);pd.DataFrame(inter).to_csv(OUT/'episode_interactions.csv',index=False)
    print('Episode summaries complete',flush=True)

def models():
    contrasts=[];metrics=[];factor=[];parity=[]
    orig=original()
    for stage in ['grid','latency','factorial','interpolation']:
        files=sorted(OUT.glob(stage+'_*.csv'))
        files=[p for p in files if p.stem.split('_')[1] in ['MY1','KC1','pm25','pm10','o3','no2']]
        if not files:continue
        allp=pd.concat([pd.read_csv(p,parse_dates=['issue']) for p in files],ignore_index=True)
        for (case,setting),g in allp.groupby(['case','setting']):
            hs={}
            for h,d in g.groupby('horizon'):
                e,w,y=errors(d);hs[h]=e
                for model in w:
                    metrics.append(dict(stage=stage,case=case,setting=setting,horizon=h,model=model,n=len(y),n_train=int(d[d.model==model].n_train.iloc[0]),MAE=e[model].mean(),RMSE=np.sqrt(((y-w[model])**2).mean()),R2=r2_score(y,w[model])))
                if stage=='factorial':
                    for kind,s in [('weather',e.HC-e.HCW),('history',e.CW-e.HCW),('weather_minus_history',e.HC-e.CW)]:
                        factor.append(dict(case=case,horizon=h,kind=kind,**mean_ci(s,family=15 if kind=='weather_minus_history' else 1)))
                if stage=='grid' and setting=='baseline':
                    o=orig[(orig.case==case)&(orig.pollutant=='o3')&(orig.horizon==h)]
                    if case=='MY1_2024':o=o[o.setting=='fixed_pre2024_all']
                    j=d.merge(o,on=['issue','model'],suffixes=('_new','_old'),validate='one_to_one')
                    assert len(j)==len(d)==len(o),(case,h,len(j),len(d),len(o))
                    md=float(abs(j.prediction_new-j.prediction_old).max());assert md<1e-7,(case,h,md)
                    parity.append(dict(case=case,horizon=h,max_absolute_prediction_difference=md,n=len(j)))
            if 1 in hs and 12 in hs and 'HC' in hs[1]:
                a=hs[1].join(hs[12],how='inner',lsuffix='1',rsuffix='12')
                delta=a.HC12-a.HCW12-a.HC1+a.HCW1
                contrasts.append(dict(stage=stage,case=case,setting=setting,gain1=(a.HC1-a.HCW1).mean(),gain12=(a.HC12-a.HCW12).mean(),**mean_ci(delta)))
    pd.DataFrame(metrics).to_csv(OUT/'new_model_metrics.csv',index=False)
    pd.DataFrame(contrasts).to_csv(OUT/'new_model_contrasts.csv',index=False)
    pd.DataFrame(factor).to_csv(OUT/'factorial_contributions.csv',index=False)
    pd.DataFrame(parity).to_csv(OUT/'baseline_parity.csv',index=False)
    print('New model summaries complete',flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('stage',choices=['original','episodes','models']);a=ap.parse_args()
    if a.stage=='original':summarize_original()
    elif a.stage=='episodes':episodes()
    else:models()
