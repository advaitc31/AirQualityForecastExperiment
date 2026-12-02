from pathlib import Path
import csv,subprocess,json,hashlib,urllib.parse
P=Path(__file__).resolve().parents[1]
variables='temperature_2m,relative_humidity_2m,surface_pressure,wind_speed_10m,wind_direction_10m,precipitation,shortwave_radiation,boundary_layer_height'
rows=[]
for r in csv.DictReader(open(P/'data/site_selection.csv')):
 if r['selected']!='True':continue
 s=r['site_id']; f=P/f'data/raw/{s}_era5.json'
 q=dict(latitude=r['latitude'],longitude=r['longitude'],start_date='2021-01-01',end_date='2025-12-31',hourly=variables,models='era5',timezone='GMT',wind_speed_unit='ms',elevation='nan',cell_selection='nearest')
 url='https://archive-api.open-meteo.com/v1/archive?'+urllib.parse.urlencode(q)
 if not f.exists():
  temp=f.with_suffix('.tmp'); subprocess.run(['curl','--fail','--silent','--show-error','--location','--retry','2','--max-time','120',url,'-o',str(temp)],check=True); temp.rename(f)
 x=json.loads(f.read_text()); assert not x.get('error'); rows.append(dict(site=s,url=url,file=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),latitude=x['latitude'],longitude=x['longitude'],units=x['hourly_units']))
 print(s,len(x['hourly']['time']),{v:sum(z is None for z in x['hourly'][v]) for v in variables.split(',')},flush=True)
(P/'data/weather_manifest.json').write_text(json.dumps(rows,indent=2))
