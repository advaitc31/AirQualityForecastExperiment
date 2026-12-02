from pathlib import Path
import csv,subprocess,concurrent.futures,hashlib,json
P=Path(__file__).resolve().parents[1]
sites=list(csv.DictReader(open(P/'data/candidate_sites.csv')))
def get(task):
 s,y=task; f=P/f'data/raw/{s}_{y}.RData'; url=f'https://uk-air.defra.gov.uk/openair/R_data/{s}_{y}.RData'
 if not f.exists():subprocess.run(['curl','--fail','--silent','--show-error','--location','--retry','2','--max-time','60',url,'-o',str(f)],check=True)
 return dict(file=f.name,url=url,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),bytes=f.stat().st_size)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 rows=list(pool.map(get,[(r['site_id'],y) for r in sites for y in range(2021,2026)]))
(P/'data/air_download_manifest.json').write_text(json.dumps(rows,indent=2)); print('Downloaded',len(rows),'files',sum(r['bytes'] for r in rows),'bytes')
