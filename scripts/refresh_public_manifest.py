"""Refresh local public-file inventory. Does not commit, publish or push."""
from pathlib import Path
import csv,hashlib
ROOT=Path(__file__).resolve().parents[1]

def main():
 files=sorted(p for p in ROOT.rglob('*') if p.is_file() and '.git' not in p.parts and '__pycache__' not in p.parts)
 files=[p for p in files if p.name not in ['PUBLIC_FILE_MANIFEST.csv','SHA256SUMS']]
 sums=ROOT/'SHA256SUMS'
 sums.write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(ROOT))+'\n' for p in files))
 files=sorted(files+[sums])
 with (ROOT/'PUBLIC_FILE_MANIFEST.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=['path','bytes','sha256']);w.writeheader()
  for p in files:w.writerow(dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
 print('Manifest covers',len(files),'files plus the manifest itself.')

if __name__=='__main__':main()
