from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];R=ROOT/'revision_v4/results';F=ROOT/'revision_v4/figures';F.mkdir(exist_ok=True)
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':300})
names={'MY1_2024':'Marylebone 2024 · Heathrow','KC1_2024':'North Kensington 2024 · ERA5','KC1_2025':'North Kensington 2025 · ERA5'}
colors={'MY1_2024':'#174A7E','KC1_2024':'#B05A21','KC1_2025':'#377C57'}
d=pd.read_csv(R/'common_horizon_metrics.csv');d=d[(d.pollutant=='o3')&d.setting.isin(['original','fixed_pre2024_all'])]
fig,axs=plt.subplots(1,2,figsize=(9,3.5),layout='constrained')
for case in names:
 a=d[d.case==case].sort_values('horizon')
 for ax,col in zip(axs,['estimate','percent_gain']):ax.plot(a.horizon,a[col],'-o',label=names[case],color=colors[case],markersize=4)
for ax in axs:
 ax.axhline(0,c='grey',lw=.7);ax.set_xticks([1,3,6,12,24]);ax.set_xlabel('Forecast horizon (hours)');ax.grid(alpha=.15)
axs[0].set_ylabel('Weather MAE gain (µg/m³)');axs[1].set_ylabel('Weather gain / HC MAE (%)')
axs[0].set_title('A  Absolute gain');axs[1].set_title('B  Relative gain')
axs[1].legend(fontsize=8,loc='upper right')
fig.savefig(F/'Figure_1_common_horizon.png');fig.savefig(F/'Figure_1_common_horizon.svg');plt.close(fig)
if (R/'new_model_contrasts.csv').exists():
 d=pd.read_csv(R/'new_model_contrasts.csv');d=d[d.stage=='grid']
 fig,axs=plt.subplots(1,3,figsize=(9,4.4),sharey=True,layout='constrained')
 order=['baseline','trees250','trees500','depth8','depthNone','leaf1','leaf8','features07']
 labs=['Baseline','250 trees','500 trees','Depth 8','Unlimited depth','Leaf size 1','Leaf size 8','70% features']
 for ax,case in zip(axs,names):
  a=d[d.case==case].set_index('setting').reindex(order)
  ax.errorbar(a.estimate,range(8),xerr=[a.estimate-a.low,a.high-a.estimate],fmt='o',color=colors[case],capsize=2,markersize=4)
  ax.axvline(0,c='grey',lw=.8);ax.set_yticks(range(8),labs);ax.set_title(case.replace('_',' '));ax.set_xlabel('12h − 1h gain (µg/m³)');ax.grid(axis='x',alpha=.15)
 axs[0].invert_yaxis();fig.savefig(F/'Figure_2_RF_settings.png');fig.savefig(F/'Figure_2_RF_settings.svg');plt.close(fig)
a=pd.read_csv(R/'daily_contrast_acf.csv');a=a[(a.pollutant=='o3')&a.setting.isin(['original','fixed_pre2024_all'])]
fig,ax=plt.subplots(figsize=(8,3),layout='constrained')
for case in names:
 z=a[a.case==case];ax.plot(z.lag_days,z.autocorrelation,'-o',ms=3,label=names[case],color=colors[case])
ax.axhline(0,c='grey',lw=.8);ax.set_xlabel('Lag (calendar days)');ax.set_ylabel('Daily contrast autocorrelation');ax.legend(fontsize=8);fig.savefig(F/'Figure_S1_autocorrelation.png');plt.close(fig)
