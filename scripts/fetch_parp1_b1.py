import requests,json,time,hashlib,datetime
from pathlib import Path
R=Path('experiment/activity/b1');R.mkdir(parents=True,exist_ok=True);C=R/'api_cache';C.mkdir(exist_ok=True)
S=requests.Session();S.headers['User-Agent']='PARP1-B1-data-audit/1.0';base='https://www.ebi.ac.uk/chembl/api/data/'
def get(url,params=None):
 for attempt in range(3):
  try:
   r=S.get(url,params=params,timeout=60);r.raise_for_status();return r.json(),r.url
  except Exception:
   if attempt==2:raise
   time.sleep(2**attempt)
status,_=get(base+'status.json');assert status['chembl_db_version']=='ChEMBL_37'
assays,_=get(base+'assay.json',{'target_chembl_id':'CHEMBL3105','relationship_type':'D','assay_type':'B','confidence_score':9,'assay_organism':'Homo sapiens','limit':1000,'only':'assay_chembl_id'});ids=[x['assay_chembl_id'] for x in assays['assays']];assert len(ids)==611
records=[];pages=[]
for i in range(0,len(ids),75):
 chunk=i//75;params={'assay_chembl_id__in':','.join(ids[i:i+75]),'standard_type':'IC50','standard_relation__exact':'=','standard_units':'nM','standard_value__gt':0,'limit':1000}
 cache=C/f'activity_chunk_{chunk:02d}.json'
 if cache.exists():j=json.loads(cache.read_text(encoding='utf-8'));url='cached'
 else:
  j,url=get(base+'activity.json',params);cache.write_text(json.dumps(j),encoding='utf-8')
 assert j['page_meta']['next'] is None,('incomplete',chunk)
 assert len(j['activities'])==j['page_meta']['total_count']
 records+=j['activities'];pages.append({'chunk':chunk,'query_url':url,'count':len(j['activities']),'sha256':hashlib.sha256(cache.read_bytes()).hexdigest()})
 print(chunk,len(j['activities']),flush=True)
 time.sleep(.3)
assert len(records)==2872 and len({r['activity_id'] for r in records})==len(records)
raw=R/'parp1_activity_raw.jsonl';raw.write_text(''.join(json.dumps(r)+'\n' for r in records),encoding='utf-8')
manifest={'accessed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':status,'target':'CHEMBL3105','direct_assay_count':len(ids),'activity_count':len(records),'pages':pages,'raw_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'raw_path':str(raw)}
(R/'fetch_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');print('DONE',len(records),flush=True)
