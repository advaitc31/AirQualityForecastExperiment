"""Audit provenance, data availability and config. Run after R, before experiments."""
import hashlib,json,platform,sys
from pathlib import Path
import numpy as np,pandas as pd,sklearn,scipy,yaml
from .core import *
c=yaml.safe_load(open('config.yaml'))
raw,qc=load_raw(c['raw_file'])
files=[c['raw_file'],'config.yaml','test.R']
records={'files_sha256':{},'software':{'python':sys.version,'numpy':np.__version__,
            'pandas':pd.__version__,'scikit_learn':sklearn.__version__,
            'scipy':scipy.__version__},'data_index':{'first':str(raw.index.min()),
            'last':str(raw.index.max()),'n_hours':len(raw)},'availability_assumptions':
            'Retrospectively finalized origin-hour observations; actual real-time availability NOT verified.'}
for path in files:
    records['files_sha256'][path]=hashlib.sha256(Path(path).read_bytes()).hexdigest()
for h in c['horizons']:
    d=construct(raw,h,c['max_forward_fill_hours'])
    assert (d.target_timestamp-d.index==pd.Timedelta(hours=h)).all()
    for p in POLLUTANTS:
        pred_cols=feats(p,'HCW')
        # Future target is a label only, never used as an input.
        assert f'{p}_target' not in pred_cols
        # Stop if no evaluable 2024 examples.
        test=(d.index>='2024-01-01') & (d.index<'2025-01-01')
        assert int((test&mask_usable(d,p,'HCW')).sum())>100,f'{p} horizon {h} insufficient'
Path('results').mkdir(exist_ok=True)
Path('results/audit_manifest.json').write_text(json.dumps(records,indent=2))
qc.to_csv('results/data_qc.csv',index=False)
print('Audit passed structural tests; source column units, sensor latency, actual meteorological availability still require human verification.')
