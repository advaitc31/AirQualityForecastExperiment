from pathlib import Path
import pandas as pd,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parents[1];OLD=P.parent/('extension_v6' if (P.parent/'extension_v6').exists() else 'geographic')
new=pd.read_csv(P/'results/common_horizon_effects.csv');old=pd.read_csv(OLD/'results/common_horizon_effects.csv');old['year']=2025
allrows=pd.concat([new,old],ignore_index=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
fig,axes=plt.subplots(2,2,figsize=(11.5,8.5),sharex=True)
series=[(2025,'RF','#0072B2','o',-.12),(2025,'HGB','#D55E00','s',-.04),(2024,'RF','#009E73','^',.04),(2024,'HGB','#CC79A7','D',.12)]
for ax,site,name in zip(axes.flat,['PLYM','TRAN','DERR','SOUT'],['Plymouth Centre','Wirral Tranmere','Derry Rosemount','Southampton Centre']):
 ax.axhline(0,color='0.35',lw=1,ls='--')
 for year,model,color,marker,offset in series:
  d=allrows.query("site==@site and year==@year and model==@model and metric=='dominance'").sort_values('horizon')
  x=np.arange(5)+offset
  ax.errorbar(x,d.effect,yerr=np.vstack([d.effect-d.family_low,d.family_high-d.effect]),fmt=marker+'-',markersize=4,color=color,lw=1,capsize=2,alpha=.85,label=f'{model} {year}')
 ax.set_title(name,fontweight='bold');ax.set_xticks(np.arange(5),['1','3','6','12','24']);ax.grid(axis='y',alpha=.18);ax.set_ylabel('MAE(HC) − MAE(CW) (µg/m³)')
for ax in axes[1]:ax.set_xlabel('Forecast horizon (hours)')
handles,labels=axes[0,0].get_legend_handles_labels();fig.legend(handles,labels,loc='upper center',ncol=4,frameon=False,bbox_to_anchor=(.5,1.0))
fig.subplots_adjust(top=.91,bottom=.08,left=.09,right=.98,hspace=.26,wspace=.24)
out=P/'figures';out.mkdir(exist_ok=True)
for ext in ['png','svg']:fig.savefig(out/f'Figure_4_year_algorithm_dominance.{ext}',dpi=300,bbox_inches='tight')
print('Saved Figure 4')
