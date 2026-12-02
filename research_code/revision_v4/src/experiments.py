"""Post-result robustness. New outputs only; original data/code are read-only."""
from pathlib import Path
import sys,json,hashlib,argparse,time,warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/'extension_v3/src')]
from src import core
import extension_replication_phase1 as phase
import validate_2025_extension as year25
OUT=ROOT/'revision_v4/results'; OUT.mkdir(exist_ok=True)
HORIZONS=[1,3,6,12,24]
BASE=dict(n_estimators=100,max_depth=12,min_samples_leaf=2,max_features=1.0,random_state=42,n_jobs=4)
GRID={'baseline':{},'trees250':{'n_estimators':250},'trees500':{'n_estimators':500},'depth8':{'max_depth':8},'depthNone':{'max_depth':None},'leaf1':{'min_samples_leaf':1},'leaf8':{'min_samples_leaf':8},'features07':{'max_features':.7}}

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()

def save(d,name):
    p=OUT/name
    if p.exists():raise FileExistsError(p)
    d.to_csv(p,index=False)

def load_cases():
    raw,_=core.load_raw(ROOT/'data/raw/london_heathrow_data.csv')
    g24,_,_=phase.load_checked(ROOT)
    year25.verify(year25.paths(ROOT))
    g25=dict(year25.load_frames(year25.paths(ROOT)))['KC1']
    cases={}
    for name,g,yr in [('MY1_2024',raw,2024),('KC1_2024',g24,2024),('KC1_2025',g25,2025)]:
        hs={}
        for h in HORIZONS:
            if name.startswith('MY1'):
                f=core.construct(g,h,0)
                f['issue']=f.index+pd.Timedelta(hours=1)
                f['target']=f.o3_target
                f['end']=f.target_timestamp+pd.Timedelta(hours=1)
                hh=core.feats('o3','H');cc=core.TIME;ww=core.WX
                ok=f[hh+cc+ww+['target']].notna().all(axis=1)
                tr=ok & f.end.le(pd.Timestamp('2024-01-01',tz='UTC'))
                # Preserve original quarterly target truncation for parity.
                qe=f.index.to_period('Q').end_time.tz_localize('UTC')+pd.Timedelta(nanoseconds=1)
                te=ok & (f.index.year==2024) & (f.target_timestamp<qe)
                f['persist']=g.o3;f['seasonal']=g.o3.shift(24-h)
            else:
                f,tr,te=(phase.frame_for_horizon(g,'o3',h) if yr==2024 else year25.frame_for_h(g,'o3',h))
                hh=year25.features('o3','HC')[:5];cc=year25.features('o3','HC')[5:];ww=year25.features('o3','HC_ERA5_RICH')[15:]
                f['issue']=f.assumed_retrospective_issue_utc;f['end']=f.target_hour_end_utc
                f['persist']=g.o3;f['seasonal']=g.o3.shift(24-h)
            assert (f.loc[tr,'end']<=pd.Timestamp(f'{yr}-01-01',tz='UTC')).all()
            hs[h]=(f,tr,te,{'H':list(hh),'C':list(cc),'W':list(ww)})
        cases[name]=hs
    return cases

def fit(f,tr,te,cols,params):
    if not cols:return np.full(int(te.sum()),f.loc[tr,'target'].mean())
    m=RandomForestRegressor(**params)
    m.fit(f.loc[tr,cols].to_numpy(float),f.loc[tr,'target'].to_numpy(float))
    return m.predict(f.loc[te,cols].to_numpy(float))

def make_row(f,tr,te,pred,case,h,model,setting):
    return pd.DataFrame({'case':case,'horizon':h,'setting':setting,'model':model,
      'issue':f.loc[te,'issue'].to_numpy(),'actual':f.loc[te,'target'].to_numpy(),
      'prediction':pred,'n_train':int(tr.sum())})

def run_models(stage):
    cases=load_cases()
    for case,hs in cases.items():
        if stage=='grid':
            for setting,changes in GRID.items():
                name=f'grid_{case}_{setting}.csv'
                if (OUT/name).exists():continue
                rows=[]
                for h in [1,12]:
                    f,tr,te,groups=hs[h]
                    for model in ['HC','HCW']:
                        cols=sum([groups[x] for x in model],[])
                        pr=fit(f,tr,te,cols,{**BASE,**changes})
                        rows.append(make_row(f,tr,te,pr,case,h,model,setting))
                save(pd.concat(rows),name);print('DONE',name,flush=True)
        elif stage=='factorial':
            for h,(f,tr,te,groups) in hs.items():
                name=f'factorial_{case}_{h}.csv'
                if (OUT/name).exists():continue
                rows=[]
                for model in ['ZERO','H','C','W','HC','HW','CW','HCW']:
                    cols=[] if model=='ZERO' else sum([groups[x] for x in model],[])
                    pr=fit(f,tr,te,cols,BASE)
                    rows.append(make_row(f,tr,te,pr,case,h,model,'baseline'))
                save(pd.concat(rows),name);print('DONE',name,flush=True)
        elif stage=='latency':
            for h,(f,tr,te,groups) in hs.items():
                if h not in [1,12]:continue
                name=f'latency_{case}_{h}.csv'
                if (OUT/name).exists():continue
                cols=groups['H']+groups['W'];frames={}
                common=pd.Series(True,index=f.index)
                for delay in [0,1,3]:
                    z=f.copy();z[cols]=f[cols].shift(delay);frames[delay]=z
                    common &= z[cols].notna().all(axis=1)
                rows=[]
                for delay,z in frames.items():
                    for model in ['HC','HCW']:
                        fs=sum([groups[x] for x in model],[])
                        pr=fit(z,tr&common,te&common,fs,BASE)
                        rows.append(make_row(z,tr&common,te&common,pr,case,h,model,str(delay)))
                save(pd.concat(rows),name);print('DONE',name,flush=True)

def interpolation():
    raw,_=core.load_raw(ROOT/'data/raw/london_heathrow_data.csv')
    filled=raw.copy();cut=pd.Timestamp('2024-01-01',tz='UTC')
    for mask in [raw.index<cut,raw.index>=cut]:filled.loc[mask]=raw.loc[mask].interpolate(method='time',limit=3,limit_area='inside')
    for p in core.POLLUTANTS:
        name=f'interpolation_{p}.csv'
        if (OUT/name).exists():continue
        frames={}
        for label,r in [('no_fill',raw),('linear3',filled)]:
            f=core.construct(r,1,0);f['target']=raw[p].shift(-1)
            f['issue']=f.index+pd.Timedelta(hours=1)
            tr=(f.target_timestamp+pd.Timedelta(hours=1)<=cut)&f[core.feats(p,'HCW')+['target']].notna().all(axis=1)
            te=(f.index>=cut)&f[core.feats(p,'HCW')+['target']].notna().all(axis=1)
            frames[label]=(f,tr,te)
        common=frames['no_fill'][2]&frames['linear3'][2]
        rows=[]
        for label,(f,tr,te) in frames.items():
            # Residualization fit on training observations only, with calendar retained.
            detrend=Ridge(alpha=1).fit(f.loc[tr,core.TIME],f.loc[tr,core.WX])
            residual_cols=['res_'+c for c in core.WX]
            ok=f[core.TIME].notna().all(axis=1)
            f.loc[ok,residual_cols]=f.loc[ok,core.WX].to_numpy()-detrend.predict(f.loc[ok,core.TIME])
            for model in ['A','B','C','D']:
                cols=core.feats(p,{'A':'H','B':'HC','C':'HCW','D':'HC'}[model])
                if model=='D':cols+=residual_cols
                pr=fit(f,tr,common,cols,BASE)
                rows.append(make_row(f,tr,common,pr,p,1,model,label))
        save(pd.concat(rows),name);print('DONE',name,flush=True)

def freeze():
    paths=[ROOT/'revision_v4/PROTOCOL.md',Path(__file__),ROOT/'data/raw/london_heathrow_data.csv',
           ROOT/'extension_v3/data/derived/extension_timebase_retro.csv',ROOT/'extension_v3/data/derived/extension_timebase_2021_2025_v1.csv',
           ROOT/'src/core.py',ROOT/'extension_v3/src/extension_replication_phase1.py',ROOT/'extension_v3/src/validate_2025_extension.py']
    doc={'created_utc':pd.Timestamp.now(tz='UTC').isoformat(),'status':'post-result exploratory',
         'hashes':{str(p.relative_to(ROOT)):sha(p) for p in paths}}
    p=ROOT/'revision_v4/lock.json'
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(doc,indent=2))

def verify():
    doc=json.loads((ROOT/'revision_v4/lock.json').read_text())
    for p,s in doc['hashes'].items():
        if sha(ROOT/p)!=s:raise ValueError('Changed locked input '+p)

if __name__=='__main__':
    warnings.filterwarnings('ignore',category=DeprecationWarning)
    a=argparse.ArgumentParser();a.add_argument('stage',choices=['freeze','grid','factorial','latency','interpolation']);v=a.parse_args()
    if v.stage=='freeze':freeze()
    else:
        verify()
        if v.stage=='interpolation':interpolation()
        else:run_models(v.stage)
