"""Plot effect sizes with no hardcoded result values."""
import argparse
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
ap=argparse.ArgumentParser();ap.add_argument('effect_csv');args=ap.parse_args()
d=pd.read_csv(args.effect_csv)
if d.empty: raise ValueError('No effects')
name=Path(args.effect_csv).stem
Path('results/figures').mkdir(parents=True,exist_ok=True)
# Show each temporal window individually instead of concealing instability in mean.
for p in d.pollutant.unique():
    x=d[d.pollutant==p]
    fig,ax=plt.subplots(figsize=(9,5))
    for (scheme,start),z in x.groupby(['scheme','test_start']):
        z=z.sort_values('horizon')
        ax.plot(z.horizon,z.percent_improvement,'o-',label=f'{scheme}: {start}')
    ax.axhline(0,linestyle='--',linewidth=1)
    ax.set(xlabel='Forecast horizon (hours)',ylabel='MAE reduction from adding weather (%)',
           title=f'{p.upper()}: incremental weather value across horizons')
    ax.legend(fontsize=7,ncol=2);fig.tight_layout()
    fig.savefig(f'results/figures/{name}_{p}.png',dpi=220);plt.close(fig)
print('Saved figures to results/figures/')
