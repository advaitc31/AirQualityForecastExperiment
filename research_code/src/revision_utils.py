"""Pure statistical utilities for the 2024 evaluation (no data-loading side effects)."""
from __future__ import annotations

import hashlib
import json
import numpy as np
import pandas as pd


def stable_seed(seed: int, *parts) -> int:
    msg = json.dumps([int(seed), *[str(v) for v in parts]], ensure_ascii=True).encode()
    return int.from_bytes(hashlib.sha256(msg).digest()[:4], 'little')


def paired_values(group: pd.DataFrame):
    """Return origin-indexed matched predictions and truth, enforcing exact pairing."""
    needed = {'origin', 'model', 'actual', 'prediction'}
    if not needed.issubset(group.columns):
        raise ValueError(f'Missing prediction columns: {needed-set(group.columns)}')
    if group.duplicated(['origin', 'model']).any():
        raise ValueError('Duplicate (origin, model) forecast pairs')
    if group['actual'].isna().any() or group['prediction'].isna().any():
        raise ValueError('Missing observations/predictions in results')
    counts = group.groupby('origin').actual.nunique(dropna=False)
    if (counts != 1).any():
        raise ValueError('Inconsistent observed truth across models')
    wide = group.pivot(index='origin', columns='model', values='prediction').sort_index()
    if not {'HC', 'HCW'}.issubset(wide.columns):
        raise ValueError('HC and HCW predictions are required')
    if wide[['HC','HCW']].isna().any().any():
        raise ValueError('Missing paired model predictions')
    truth = group.drop_duplicates('origin').set_index('origin').actual.reindex(wide.index)
    if truth.isna().any() or not np.isfinite(truth.to_numpy()).all():
        raise ValueError('Bad truth values')
    if not np.isfinite(wide[['HC','HCW']].to_numpy()).all():
        raise ValueError('Non-finite predictions')
    return wide, truth


def hourly_paired_gain(group: pd.DataFrame) -> pd.Series:
    wide, truth = paired_values(group)
    return (abs(wide['HC']-truth)-abs(wide['HCW']-truth)).rename('gain')


def weighted_circular_day_bootstrap(gain: pd.Series, block_days: int,
                                    draws: int, seed: int,
                                    family_size: int = 1) -> dict:
    """Bootstrap *hour-weighted* mean gain using adjacent UTC calendar-day blocks.

    Missing calendar days carry zero eligible hours, preserving calendar spacing.
    Every resample uses the ratio of total hourly gain to total eligible hours.
    Confidence bands are percentile intervals and depend on block assumptions.
    """
    if not isinstance(gain.index, pd.DatetimeIndex):
        raise TypeError('Hourly gains must have datetime forecast-origin index')
    if gain.index.has_duplicates or gain.empty or gain.isna().any():
        raise ValueError('Duplicate, missing or empty hourly gains')
    if not np.isfinite(gain.to_numpy()).all():
        raise ValueError('Non-finite hourly gains')
    if block_days < 1 or draws < 100 or family_size < 1:
        raise ValueError('Invalid bootstrap parameters')
    gain = gain.sort_index().copy()
    gain.index = pd.to_datetime(gain.index, utc=True)
    dsum = gain.resample('D').sum().to_numpy(dtype=float)
    dcount = gain.resample('D').count().to_numpy(dtype=np.int64)
    n = len(dsum)
    if n < block_days * 2 or dcount.sum() == 0:
        return dict(n_days=n, n_hours=int(dcount.sum()), ci_low=np.nan, ci_high=np.nan,
                    family_ci_low=np.nan, family_ci_high=np.nan)
    observed = float(gain.mean())
    rng = np.random.default_rng(int(seed))
    sample = np.empty(draws, dtype=float)
    for i in range(draws):
        starts = rng.integers(0, n, size=(n+block_days-1)//block_days)
        ix = (starts[:,None]+np.arange(block_days)[None,:]) % n
        ix = ix.ravel()[:n]
        denom = dcount[ix].sum()
        sample[i] = dsum[ix].sum()/denom if denom else np.nan
    sample = sample[np.isfinite(sample)]
    if len(sample) < draws * 0.95:
        raise ValueError('Too many bootstrap samples without eligible observations')
    alpha = 0.05
    point = np.percentile(sample, [100*alpha/2, 100*(1-alpha/2)])
    family_alpha = alpha / family_size
    family = np.percentile(sample, [100*family_alpha/2, 100*(1-family_alpha/2)])
    return dict(observed_hourly_mean=observed, n_days=n, n_hours=int(dcount.sum()),
                ci_low=float(point[0]), ci_high=float(point[1]),
                family_ci_low=float(family[0]), family_ci_high=float(family[1]))


def exact_horizon_training_changes(raw_pollutant: pd.Series, horizon: int,
                                   train_start: str, train_end: str) -> pd.Series:
    """Only changes spanning exactly h elapsed hours; both timestamps in training."""
    if horizon < 1:
        raise ValueError('Horizon must be >= 1 hour')
    series = raw_pollutant.sort_index()
    if not isinstance(series.index, pd.DatetimeIndex):
        raise TypeError('Expected indexed hourly time series')
    if series.index.has_duplicates:
        raise ValueError('Non-unique hourly input')
    start = pd.Timestamp(train_start, tz='UTC')
    end = pd.Timestamp(train_end, tz='UTC')
    # Reindex rather than shift on observed-only rows: no false across-gap differences.
    full = pd.date_range(start,end-pd.Timedelta(hours=1),freq='h',tz='UTC')
    v = series.reindex(full)
    return v.diff(horizon).abs().dropna()
