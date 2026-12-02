"""Freeze/verify analysis code, settings and data before one-time holdout evaluation.

Usage (only after human methods/source checks): python -m src.protocol freeze
Never interpret this lock as proof of realtime sensor release availability.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

LOCK = Path('results/holdout_lock.json')
FILES = [
    'config.yaml', 'src/core.py', 'src/run.py', 'src/analyze.py',
    'src/extra.py', 'src/revision_utils.py', 'src/protocol.py',
    'data/raw/london_heathrow_data.csv',
]


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path,'rb') as stream:
        for piece in iter(lambda:stream.read(2*1024*1024),b''):
            h.update(piece)
    return h.hexdigest()


def verify_lock() -> dict:
    if not LOCK.exists():
        raise SystemExit('Holdout LOCK MISSING. Complete external/source checks, then run python -m src.protocol freeze.')
    doc = json.loads(LOCK.read_text())
    if doc.get('protocol_version') != 2:
        raise SystemExit('Unknown holdout protocol lock version')
    actual = {path:sha256(path) for path in FILES}
    if doc['sha256'] != actual:
        changed = [p for p in FILES if doc['sha256'].get(p) != actual.get(p)]
        raise SystemExit(f'FROZEN FILES CHANGED: {changed}. Do not proceed until investigated and lock history documented.')
    return doc


def freeze() -> None:
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    if LOCK.exists():
        raise SystemExit('Holdout lock already exists; will not overwrite a prior freeze.')
    doc = {
        'protocol_version':2,
        'created_utc':datetime.now(timezone.utc).isoformat(),
        'primary_model':'RF fixed parameters: 100 trees, max_depth 12, min_samples_leaf 2, seed 42',
        'primary_scheme':'fixed_pre2024_all',
        'primary_contrast':'weather gain at 12h MINUS gain at 1h on identical origins',
        'primary_family':'Four contrasts, one for each pollutant; 7-day blocks; Bonferroni factor 4',
        'secondary_scheme':'fixed_pre2024_trailing365',
        'prediction_information':'Observed origin-time weather; retrospective hindcast, real-time availability unverified',
        'sha256':{path:sha256(path) for path in FILES},
    }
    LOCK.write_text(json.dumps(doc,indent=2,sort_keys=True)+'\n')
    print('CREATED',LOCK,'— holdout settings and data hashes frozen. This does NOT run 2024.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['freeze','verify'])
    args=parser.parse_args()
    if args.command=='freeze':freeze()
    else:
        verify_lock()
        print('PASS: all frozen files match.')
