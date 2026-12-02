import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd,numpy as np
from pathlib import Path
P=Path(__file__).resolve().parents[1];O=P/'figures';O.mkdir(exist_ok=True)
a=pd.read_csv(P/'results/primary_contrasts.csv');a=a[(a.model=='RF')&(a.block_days==7)]
labels={'PLYM':'Plymouth','TRAN':'Wirral Tranmere','DERR':'Derry Rosemount','SOUT':'Southampton','Equal_site_mean':'Equal-site mean'}
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
f,ax=plt.subplots(figsize=(7.2,4.2),layout='constrained')
for i,r in enumerate(a.itertuples()):
 lo,hi=(r.ci_low,r.ci_high) if r.site=='Equal_site_mean' else (r.family_low,r.family_high)
 ax.errorbar(r.effect,i,xerr=[[r.effect-lo],[hi-r.effect]],fmt='D' if r.site=='Equal_site_mean' else 'o',color='#215b8a',capsize=4)
ax.axvline(0,color='gray',linestyle='--',linewidth=1);ax.set_yticks(range(len(a)),[labels[s] for s in a.site]);ax.invert_yaxis();ax.set_xlabel('Twelve-minus-one-hour weather gain (µg/m³)');ax.set_title('Independent geographic ozone evaluation in 2025')
f.savefig(O/'Figure_3_geographic_replication.png',dpi=300);f.savefig(O/'Figure_3_geographic_replication.svg');plt.close(f)
b=pd.read_csv(P/'results/common_horizon_effects.csv');b=b[(b.model=='RF')&(b.metric=='gain')]
f,axs=plt.subplots(1,2,figsize=(8,3.6),layout='constrained')
for s,g in b.groupby('site',sort=False):
 for ax,col in zip(axs,['effect','relative_effect']):ax.plot(g.horizon,g[col],marker='o',label=labels[s]);ax.axhline(0,color='gray',linewidth=.5);ax.set_xticks([1,3,6,12,24]);ax.set_xlabel('Horizon (hours)')
axs[0].set_ylabel('Weather gain (µg/m³)');axs[1].set_ylabel('Weather gain (% of HC MAE)');axs[0].legend(fontsize=8,frameon=False)
f.savefig(O/'Figure_S2_geographic_horizons.png',dpi=300);f.savefig(O/'Figure_S2_geographic_horizons.svg');plt.close(f)
