"""2023-only sensitivity to hourly measurement availability.

Run from the air_quality_resubmission project root:
    python latency_sensitivity.py

No 2024 targets are scored. The original src/core.py, config.yaml, development
predictions, and sealed 2024 holdout are not modified.

Assumption: columns indexed by t summarize the hour starting t, so a delay of
L hours means the newest used observations are indexed by t-L. A two-hour lag
is a *timing stress test*, not proof of real-world publication availability.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import numpy as np
import pandas as pd
import yaml
from src.core import POLLUTANTS, load_raw, construct, mask_usable, fit_predict

WX_SOURCE = ['temperature', 'humidity', 'pressure', 'wind_speed', 'wind_direction']
TRAIN_START, TRAIN_END = '2021-01-01', '2023-07-01'
TEST_START, TEST_END = '2023-07-01', '2024-01-01'


def lagged_frame(raw: pd.DataFrame, horizon: int, lag_hours: int) -> pd.DataFrame:
    """Shift *inputs* back L complete hours, leaving targets and dates untouched."""
    if not isinstance(lag_hours, (int, np.integer)) or lag_hours < 1:
        raise ValueError('lag_hours must be a positive integer')
    d = construct(raw, horizon, max_ffill=0)
    for c in WX_SOURCE:
        d[c] = raw[c].shift(lag_hours)
    angle = np.deg2rad(d['wind_direction'])
    d['wind_u'] = d['wind_speed'] * np.sin(angle)
    d['wind_v'] = d['wind_speed'] * np.cos(angle)
    for p in POLLUTANTS:
        for k in (0, 1, 2, 5, 23):
            d[f'{p}_lag_{k}'] = raw[p].shift(lag_hours + k)
    return d


def paired_test(d, p, h, lag, common, rf, seed):
    out = []
    for group in ('HC', 'HCW'):
        x = fit_predict(d, p, group,
                        TRAIN_START, TRAIN_END, TEST_START, TEST_END,
                        architecture='rf', params=rf, seed=seed,
                        strict_common=common)
        x['pollutant'] = p
        x['horizon'] = h
        x['lag_hours'] = lag
        x['model'] = group
        x['scheme'] = 'fixed_2023_jul_dec'
        out.append(x)
    return pd.concat(out, ignore_index=True)


def summarize(predictions):
    keys = ['pollutant', 'horizon', 'lag_hours']
    records = []
    effects = []
    for key, g in predictions.groupby(keys):
        wide = g.pivot(index='origin', columns='model', values='prediction')
        actual = g.drop_duplicates('origin').set_index('origin')['actual'].reindex(wide.index)
        if wide.isna().any().any() or actual.isna().any() or len(g) != 2 * len(wide):
            raise ValueError('Unpaired HC/HCW predictions for ' + str(key))
        hc = np.abs(wide['HC'] - actual)
        hcw = np.abs(wide['HCW'] - actual)
        improvement = hc - hcw
        records.append(dict(zip(keys,key)) | {
            'n':len(wide), 'MAE_HC':hc.mean(), 'MAE_HCW':hcw.mean(),
            'MAE_improvement':improvement.mean(),
            'percent_improvement':100 * improvement.mean() / hc.mean()})
        effects.append(pd.DataFrame({**dict(zip(keys,key)), 'origin':wide.index, 'gain':improvement.values}))
    metrics = pd.DataFrame(records).sort_values(keys).reset_index(drop=True)
    gain = pd.concat(effects, ignore_index=True)
    contrasts = []
    for (p,lag), grp in gain.groupby(['pollutant', 'lag_hours']):
        one = grp.loc[grp.horizon==1, ['origin','gain']].rename(columns={'gain':'gain_1h'})
        for h in sorted(x for x in grp.horizon.unique() if x != 1):
            longer = grp.loc[grp.horizon==h, ['origin','gain']].rename(columns={'gain':'gain_h'})
            aligned = one.merge(longer, on='origin', validate='one_to_one')
            if len(aligned) < 10:
                continue
            contrasts.append({'pollutant':p, 'lag_hours':lag, 'horizon':int(h),
                'n_matched_origins':len(aligned), 'gain_1h':aligned.gain_1h.mean(),
                'gain_h':aligned.gain_h.mean(),
                'h_minus_1_gain':(aligned.gain_h - aligned.gain_1h).mean()})
    return metrics, pd.DataFrame(contrasts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lags', type=int, nargs='+', default=[1,2],
                        help='Use observations timestamped t-lag at forecast origin t (default 1 2)')
    args = parser.parse_args()
    lags = sorted(set(args.lags))
    if len(lags) < 1 or min(lags) < 1:
        parser.error('Use positive lag hours')
    cfg = yaml.safe_load(Path('config.yaml').read_text())
    outputs = [Path('results/development_latency_predictions.csv'),
               Path('results/development_latency_metrics.csv'),
               Path('results/development_latency_horizon_contrasts.csv')]
    for path in outputs:
        if path.exists():
            raise SystemExit(f'{path} already exists; archive it before deliberately rerunning')
    raw, _ = load_raw(cfg['raw_file'])
    results = []
    for h in cfg['horizons']:
        lag_data = {lag:lagged_frame(raw,int(h),int(lag)) for lag in lags}
        for p in cfg['pollutants']:
            # Same train and test sample across lag choices within pollutant and horizon.
            same = pd.Series(True, index=raw.index)
            for lag in lags:
                same &= mask_usable(lag_data[lag],p,'HCW')
            for lag in lags:
                print(f'2023 latency sensitivity: {p} {h}h horizon; origin input lag {lag}h',flush=True)
                results.append(paired_test(lag_data[lag],p,int(h),lag,same,cfg['rf'],cfg['seed']))
    preds = pd.concat(results, ignore_index=True)
    times = pd.to_datetime(preds['target_time'],utc=True)
    if not (times < pd.Timestamp(TEST_END,tz='UTC')).all():
        raise AssertionError('A 2024 target appeared in development evaluation; refusing to save')
    if not (pd.to_datetime(preds['origin'],utc=True) >= pd.Timestamp(TEST_START,tz='UTC')).all():
        raise AssertionError('Evaluation origin precedes development test start')
    metrics, contrasts = summarize(preds)
    outputs[0].parent.mkdir(parents=True,exist_ok=True)
    preds.to_csv(outputs[0],index=False)
    metrics.to_csv(outputs[1],index=False)
    contrasts.to_csv(outputs[2],index=False)
    print('Saved development-only predictions, MAE metrics, and matched-origin contrasts:',
          ', '.join(str(x) for x in outputs))

if __name__=='__main__':
    main()
