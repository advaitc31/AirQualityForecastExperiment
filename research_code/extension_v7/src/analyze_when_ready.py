"""Execution-only wrapper: wait for atomic fit outputs and save an interim checkpoint.
The locked analyze.py remains unchanged and determines every statistic. This wrapper
can be omitted when all fits have completed. The final audit uses final output files.
"""
import sys,time,inspect
import pandas as pd
from threadpoolctl import threadpool_limits
import analyze as a
original_load=a.load

def waiting_load(year,site,h,model,seed=42):
 if not (year==2025 and model in ['RF','Ridge'] and seed==42):
  path=a.P/f'results/pred_{year}_{site}_{h}_{model}_{seed}.csv.gz'
  if not path.exists():print('WAITING FOR',path.name,flush=True)
  deadline=time.monotonic()+7200
  while not path.exists():
   if time.monotonic()>deadline:raise TimeoutError(path)
   time.sleep(2)
 return original_load(year,site,h,model,seed)
a.load=waiting_load
# Publish completed primary statistics once, before the seed stage. No calculation changes.
lines,start=inspect.getsourcelines(a.analyze)
checkpoint_line=next(start+i for i,t in enumerate(lines) if 'for seed in [42]' in t)
def trace(frame,event,arg):
 if frame.f_code is not a.analyze.__code__:return None
 if event=='line' and frame.f_lineno==checkpoint_line:
  out=a.P/'results/interim';out.mkdir(exist_ok=True)
  for name,var in [('primary_contrasts','primary'),('common_horizon_effects','curves'),('model_metrics','metrics'),('quarter_metrics','quarter'),('algorithm_differences','direct'),('algorithm_dominance_differences','direct_curve')]:pd.DataFrame(frame.f_locals[var]).to_csv(out/f'{name}.csv',index=False)
  print('PRIMARY CHECKPOINT AVAILABLE; seed analysis continuing',flush=True)
  sys.settrace(None)
 return trace
sys.settrace(trace)
with threadpool_limits(limits=2):a.analyze()
