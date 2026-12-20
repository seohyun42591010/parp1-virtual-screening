"""Bounded, resumable D-2 Mol2Mol sampling and evaluation. Existing inputs are read only."""
import argparse
import csv
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / 'configs/d2/run.json'
SEEDS = ROOT / 'experiment/d1/reinvent_seed_candidates.csv'
PRIOR = ROOT / 'experiment/environment/d2/mol2mol_medium_similarity.prior'
REINVENT = Path('C:/Users/DS/anaconda3/envs/reinvent4/Scripts/reinvent.exe')
ADMET_PY = ROOT / '.venv-admet/Scripts/python.exe'
PARPI_PY = ROOT / '.venv-parpi/Scripts/python.exe'
STAGES = ['generate', 'qc', 'predict', 'select', 'dock', 'summary']

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda:f.read(1024*1024), b''): h.update(b)
    return h.hexdigest()

def atomic_json(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    q = p.with_suffix(p.suffix+'.tmp')
    q.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(q, p)

def atomic_csv(p, rows, columns):
    p.parent.mkdir(parents=True, exist_ok=True)
    q = p.with_suffix(p.suffix+'.tmp')
    with q.open('w', encoding='utf-8', newline='') as f:
        w=csv.DictWriter(f, fieldnames=columns, extrasaction='ignore');w.writeheader();w.writerows(rows)
    os.replace(q,p)

def rows(p):
    with p.open(encoding='utf-8', newline='') as f:return list(csv.DictReader(f))

def receipt(run, name, files, ident, extra=None):
    atomic_json(run/(name+'.json'), {'identity':ident,'files':{str(p.relative_to(run)): {'sha256':sha(p),'bytes':p.stat().st_size,'rows':len(rows(p)) if p.suffix=='.csv' else None} for p in files},**(extra or {})})

def verified(run, name, ident):
    p=run/(name+'.json')
    if not p.exists():return False
    v=json.loads(p.read_text(encoding='utf-8'))
    if v['identity']!=ident:raise RuntimeError(name+' identity mismatch; use a new run ID')
    for f,meta in v['files'].items():
        q=run/f
        if not q.exists() or sha(q)!=meta['sha256'] or q.stat().st_size!=meta['bytes'] or (meta['rows'] is not None and len(rows(q))!=meta['rows']):raise RuntimeError(name+' receipt mismatch: '+f)
    return True

def resource():
    import psutil
    v=psutil.virtual_memory(); p=psutil.Process()
    result={'rss_gb':round(p.memory_info().rss/1e9,3),'ram_available_gb':round(v.available/1e9,3),'disk_free_gb':round(shutil.disk_usage(ROOT).free/1e9,2)}
    if os.name=='nt':
        import ctypes
        class M(ctypes.Structure):
            _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong),('total_phys',ctypes.c_ulonglong),('avail_phys',ctypes.c_ulonglong),('total_page',ctypes.c_ulonglong),('avail_page',ctypes.c_ulonglong),('total_virtual',ctypes.c_ulonglong),('avail_virtual',ctypes.c_ulonglong),('avail_extended',ctypes.c_ulonglong)]
        m=M();m.length=ctypes.sizeof(m);ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m));result['commit_fraction']=round(1-m.avail_page/m.total_page,3)
    try:
        g=subprocess.run(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5)
        if g.returncode==0:result['gpu_free_mib']=int(g.stdout.splitlines()[0].strip())
    except Exception:pass
    return result

def guard(cfg):
    r=resource()
    if r.get('commit_fraction',0)>=cfg['max_commit_fraction'] or r['disk_free_gb']<cfg['min_disk_gb']:raise RuntimeError('resource guard '+str(r))
    return r

def config(mode):
    c=json.loads(CFG.read_text(encoding='utf-8'))
    run=ROOT/'experiment/generation/d2'/mode
    run.mkdir(parents=True,exist_ok=True)
    seed_rows=rows(SEEDS)
    if [x['candidate_id'] for x in seed_rows]!=c['seed_ids']:raise RuntimeError('Seed order changed')
    inputs={str(p.relative_to(ROOT)):sha(p) for p in [CFG,SEEDS,PRIOR,ROOT/'scripts/d2_pipeline.py',ROOT/'scripts/d2_figures.py',ROOT/'scripts/run_d2.ps1',ROOT/'configs/c3_docking.json',ROOT/'experiment/c2/morgan_rf.joblib',ROOT/'experiment/solubility/b1_1/esol_descriptor_mlp.pt']}
    inputs['reinvent_version']=subprocess.check_output([str(REINVENT),'--version'],text=True).strip()
    identity=hashlib.sha256(json.dumps({'mode':mode,'inputs':inputs},sort_keys=True).encode()).hexdigest()
    frozen=run/'identity.json'
    if frozen.exists():
        if json.loads(frozen.read_text(encoding='utf-8'))['identity']!=identity:raise RuntimeError('Input/config/code changed; use a new run ID')
    else:atomic_json(frozen,{'identity':identity,'inputs':inputs,'mode':mode})
    return c,run,seed_rows,identity

def generate(c,run,seeds,ident,mode,max_new=0):
    if verified(run,'generate',ident):return
    count=0
    for si,seed in enumerate(seeds):
        sid=seed['candidate_id']
        for block in range(c['pilot_blocks'] if mode=='pilot' else c['full_blocks']):
            stem=f'{sid}_{block:02d}'; out=run/(stem+'.csv')
            if verified(run,stem,ident):continue
            if out.exists():raise RuntimeError('Unreceipted generation '+stem)
            if max_new and count>=max_new:return
            guard(c); smi=run/(stem+'.smi');toml=run/(stem+'.toml')
            smi.write_text(seed['parent_smiles']+'\n',encoding='utf-8')
            n=c['pilot_per_block'] if mode=='pilot' else c['full_per_block']
            manual=mode=='pilot' and block==0 and (run/(sid+'_raw.csv')).exists()
            rng=c['rng_base']+(si if manual else si*100+block)
            raw=run/(sid+'_raw.csv') if manual else run/(stem+'_raw.csv')
            if manual:
                shutil.copyfile(run/(sid+'.toml'),toml)
            else:
                toml.write_text('run_type = "sampling"\ndevice = "cpu"\n[parameters]\nmodel_file = "'+PRIOR.resolve().as_posix()+'"\nsmiles_file = "'+smi.resolve().as_posix()+'"\noutput_file = "'+raw.resolve().as_posix()+'"\nnum_smiles = '+str(n)+'\nunique_molecules = false\nrandomize_smiles = false\nsample_strategy = "multinomial"\ntemperature = 1.0\n',encoding='utf-8')
            t=time.monotonic()
            if not manual:
                p=subprocess.run([str(REINVENT),str(toml),'--seed',str(rng),'-l',str(run/(stem+'.log'))],cwd=ROOT)
                if p.returncode or not raw.exists():raise RuntimeError('REINVENT failed '+stem)
            rawrows=rows(raw)
            if len(rawrows)!=n or any(x['Input_SMILES']!=seed['parent_smiles'] for x in rawrows):raise RuntimeError('generation count or seed mismatch '+stem)
            for j,x in enumerate(rawrows):x.update({'seed_id':sid,'source_smiles':seed['parent_smiles'],'block':block,'rng_seed':rng,'attempt':j+1,'prior_sha256':sha(PRIOR)})
            atomic_csv(out,rawrows,list(rawrows[0]))
            receipt(run,stem,[smi,toml,raw,out],ident,{'attempts':n,'output_rows':len(rawrows),'elapsed_s':round(time.monotonic()-t,2),'resources':resource()})
            count+=1;print(json.dumps({'stage':'generate','block':stem,'done':count,'elapsed_s':round(time.monotonic()-t,2),'resources':resource()}),flush=True)
    units=[run/(f'{s["candidate_id"]}_{b:02d}.csv') for s in seeds for b in range(c['pilot_blocks'] if mode=='pilot' else c['full_blocks'])]
    if all(p.exists() for p in units):receipt(run,'generate',units,ident,{'attempts':sum(len(rows(p)) for p in units),'blocks':len(units)})

def qc(c,run,seeds,ident,mode):
    if verified(run,'qc',ident):return
    from rdkit import Chem,DataStructs
    from rdkit.Chem import Descriptors,Crippen,rdMolDescriptors,rdFingerprintGenerator
    from rdkit.Chem.MolStandardize import rdMolStandardize
    from rdkit.Chem.Scaffolds import MurckoScaffold
    gen=rdFingerprintGenerator.GetMorganGenerator(radius=2,fpSize=2048,includeChirality=True)
    fps={x['candidate_id']:gen.GetFingerprint(Chem.MolFromSmiles(x['parent_smiles'])) for x in seeds}
    final=rows(ROOT/'experiment/d1/final_candidates.csv')
    finalfps=[gen.GetFingerprint(Chem.MolFromSmiles(x['parent_smiles'])) for x in final]
    known={}
    for path,col in [(ROOT/'experiment/activity/b1/parp1_curated.csv','smiles'),(ROOT/'experiment/d1/final_candidates.csv','parent_smiles')]:
        for x in rows(path):
            m=Chem.MolFromSmiles(x[col]);
            if m:known[Chem.MolToSmiles(m,isomericSmiles=True)]=1
    result=[]; seen={}
    for seed in seeds:
        sid=seed['candidate_id']
        for block in range(c['pilot_blocks'] if mode=='pilot' else c['full_blocks']):
            stem=f'{sid}_{block:02d}'
            if not verified(run,stem,ident):raise RuntimeError('generation incomplete '+stem)
            for x in rows(run/(stem+'.csv')):
                raw=x['SMILES'];m=Chem.MolFromSmiles(raw) if raw else None
                x['valid']=bool(m);x['reject_reason']='';x['structure_key']='';x['connectivity_key']='';x['eligible']=False
                if not m:x['reject_reason']='invalid_smiles';result.append(x);continue
                x['raw_isomeric_smiles']=Chem.MolToSmiles(m,isomericSmiles=True)
                m=rdMolStandardize.Uncharger().uncharge(rdMolStandardize.FragmentParent(m))
                x['structure_key']=Chem.MolToSmiles(m,isomericSmiles=True)
                x['connectivity_key']=Chem.MolToSmiles(m,isomericSmiles=False)
                x['single_component']=len(Chem.GetMolFrags(m))==1
                x['parent_duplicate']=x['structure_key']==Chem.MolToSmiles(Chem.MolFromSmiles(x['source_smiles']),isomericSmiles=True)
                x['known_570_or_final_duplicate']=x['structure_key'] in known
                x['run_duplicate']=x['structure_key'] in seen
                seen.setdefault(x['structure_key'],[]).append(sid)
                x['mw']=Descriptors.MolWt(m);x['logp']=Crippen.MolLogP(m);x['hbd']=rdMolDescriptors.CalcNumHBD(m);x['hba']=rdMolDescriptors.CalcNumHBA(m);x['rotb']=rdMolDescriptors.CalcNumRotatableBonds(m)
                x['lipinski_violations']=sum([x['mw']>500,x['logp']>5,x['hbd']>5,x['hba']>10])
                x['scaffold']=MurckoScaffold.MurckoScaffoldSmiles(mol=m,includeChirality=True)
                x['unassigned_stereo']=any(z=='?' for _,z in Chem.FindMolChiralCenters(m,includeUnassigned=True)) or any(str(z.specified)=='Unspecified' and str(z.type)=='Bond_Double' for z in Chem.FindPotentialStereo(m))
                fp=gen.GetFingerprint(m);x['tanimoto_seed']=DataStructs.TanimotoSimilarity(fp,fps[sid]);x['max_tanimoto_final']=max(DataStructs.BulkTanimotoSimilarity(fp,finalfps))
                x['eligible']=x['single_component'] and x['lipinski_violations']<=1 and not x['parent_duplicate'] and not x['known_570_or_final_duplicate']
                if not x['single_component']:x['reject_reason']='multicomponent'
                elif x['lipinski_violations']>1:x['reject_reason']='lipinski'
                elif x['parent_duplicate']:x['reject_reason']='seed_duplicate'
                elif x['known_570_or_final_duplicate']:x['reject_reason']='known_duplicate'
                result.append(x)
    out=run/'normalized.csv';atomic_csv(out,result,list(result[0]));receipt(run,'qc',[out],ident,{'attempt_rows':len(result),'valid':sum(x['valid'] for x in result),'unique':len(seen),'eligible_unique':len({x['structure_key'] for x in result if x['eligible']}),'library_coverage':'curated_570_and_final_6_only; full_source_pending'})

def novelty(c,run,ident):
    """Explicit user-run streaming full-original comparison; no full source claim before this finishes."""
    if verified(run,'novelty_receipt',ident):return
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog('rdApp.*')
    target={x['structure_key'] for x in rows(run/'normalized.csv') if x['structure_key']}
    target_conn={x['connectivity_key'] for x in rows(run/'normalized.csv') if x['structure_key']}
    source=ROOT/'chembl_37_id_smiles/chembl_37_id_smiles.txt'
    c1=ROOT/'experiment/activity/c1/full';frozen=json.loads((c1/'config.json').read_text(encoding='utf-8'))
    done=json.loads((c1/'full_complete.json').read_text(encoding='utf-8'))
    if frozen['config']['source_sha256']!=sha(source) or done['source_rows']!=2897819 or done['config_hash']!=frozen['hash']:raise RuntimeError('C-1 full source provenance mismatch')
    db=sqlite3.connect('file:'+(c1/'index.sqlite').resolve().as_posix()+'?mode=ro',uri=True)
    n,lo,hi=db.execute('select count(*),min(source_row),max(source_row) from source_rows').fetchone()
    if (n,lo,hi)!=(2897819,1,2897819):raise RuntimeError('C-1 source index coverage mismatch')
    progress=run/'novelty_progress.json'
    if progress.exists():
        state=json.loads(progress.read_text(encoding='utf-8'))
        if state['identity']!=ident or state['source_sha256']!=frozen['config']['source_sha256']:raise RuntimeError('Novelty progress input mismatch')
    else:state={'identity':ident,'source_sha256':frozen['config']['source_sha256'],'last_row':0,'excluded_rows':0,'isomeric_matches':[],'connectivity_matches':[]}
    iso=set(state['isomeric_matches']);conn=set(state['connectivity_matches']);last=state['last_row']
    cursor=db.execute('select source_row,parent_smiles,status from source_rows where source_row>? order by source_row',(last,))
    while True:
        batch=cursor.fetchmany(10000)
        if not batch:break
        guard(c)
        for rowno,parent,status in batch:
            if status!='ok' or not parent:state['excluded_rows']+=1;continue
            if parent in target:iso.add(parent)
            m=Chem.MolFromSmiles(parent)
            if m and (key:=Chem.MolToSmiles(m,isomericSmiles=False)) in target_conn:conn.add(key)
        last=batch[-1][0]
        state.update(last_row=last,isomeric_matches=sorted(iso),connectivity_matches=sorted(conn))
        atomic_json(progress,state)
        if last%100000<10000:print(json.dumps({'stage':'novelty','rows':last,'excluded':state['excluded_rows'],'resources':resource()}),flush=True)
    db.close()
    if last!=2897819:raise RuntimeError('full source index count changed')
    out=run/'novelty.json';atomic_json(out,{'source_sha256':state['source_sha256'],'rows':last,'parse_or_preprocess_failures':state['excluded_rows'],'expected_rows':2897819,'coverage_complete':True,'isomeric_matches':sorted(iso),'connectivity_matches':sorted(conn),'source':'C-1 complete source_rows index, all original rows, FragmentParent+Uncharger'})
    receipt(run,'novelty_receipt',[out],ident)

def predict(c,run,ident):
    if verified(run,'predict',ident):return
    if not verified(run,'qc',ident):raise RuntimeError('QC incomplete')
    eligible={x['structure_key']:x for x in rows(run/'normalized.csv') if x['eligible']=='True'}
    if not eligible:raise RuntimeError('No QC eligible molecules')
    from rdkit import Chem
    from rdkit.Chem import Descriptors,Crippen,rdMolDescriptors,rdFingerprintGenerator
    import numpy as np,torch,joblib,pandas as pd
    from torch import nn
    torch.set_num_threads(1)
    gen=rdFingerprintGenerator.GetMorganGenerator(radius=2,fpSize=2048)
    rf=joblib.load(ROOT/'experiment/c2/morgan_rf.joblib')['model']
    ck=torch.load(ROOT/'experiment/solubility/b1_1/esol_descriptor_mlp.pt',map_location='cpu',weights_only=False)
    em=nn.Sequential(nn.Linear(8,64),nn.ReLU(),nn.Linear(64,32),nn.ReLU(),nn.Linear(32,1));em.load_state_dict(ck['state_dict']);em.eval()
    curated=rows(ROOT/'experiment/activity/b1/parp1_curated.csv');trainfps=[gen.GetFingerprint(Chem.MolFromSmiles(x['smiles'])) for x in curated if x['split']=='train']
    from rdkit import DataStructs
    results=[]; keys=sorted(eligible)
    for start in range(0,len(keys),c['predict_chunk']):
        stem=f'pred_{start//c["predict_chunk"]:04d}';path=run/(stem+'.csv')
        if verified(run,stem,ident):results+=rows(path);continue
        if path.exists():raise RuntimeError('Unreceipted prediction '+stem)
        guard(c);part=keys[start:start+c['predict_chunk']];mols=[Chem.MolFromSmiles(s) for s in part]
        x=np.array([gen.GetFingerprintAsNumPy(m) for m in mols],dtype=np.uint8)
        vals=rf.predict(x)
        features=np.array([[Descriptors.MolWt(m),Crippen.MolLogP(m),rdMolDescriptors.CalcTPSA(m),rdMolDescriptors.CalcNumHBD(m),rdMolDescriptors.CalcNumHBA(m),rdMolDescriptors.CalcNumRotatableBonds(m),rdMolDescriptors.CalcNumRings(m),rdMolDescriptors.CalcFractionCSP3(m)] for m in mols],dtype=np.float32)
        z=((features-ck['scaler_mean'])/ck['scaler_scale']).astype(np.float32)
        with torch.no_grad():esol=(em(torch.from_numpy(z)).numpy().ravel()*ck['label_std']+ck['label_mean'])
        inp=run/(stem+'_parpi_input.csv');raw=run/(stem+'_parpi_raw.csv')
        atomic_csv(inp,[{'SMILES':s} for s in part],['SMILES'])
        proc=subprocess.run([str(PARPI_PY),str(ROOT/'scripts/parpi_predict_logged.py'),'--predict_path',str(inp),'--model_path',str(ROOT/'models/PARPi-Predict/trained_model/model.pt'),'--result_path',str(raw)],cwd=ROOT/'models/PARPi-Predict',capture_output=True,text=True,encoding='utf-8',errors='replace')
        (run/(stem+'_parpi.log')).write_text(proc.stdout+'\n'+proc.stderr,encoding='utf-8')
        if proc.returncode or not raw.exists():raise RuntimeError('PARPi failed '+stem)
        parpi=pd.read_csv(raw)
        if len(parpi)!=len(part):raise RuntimeError('PARPi row mismatch')
        admet_code='from admet_ai import ADMETModel\nimport pandas as pd,sys\na=pd.read_csv(sys.argv[1]);p=ADMETModel(num_workers=0).predict(a.SMILES.tolist());p.to_csv(sys.argv[2],index=False)\n'
        adraw=run/(stem+'_admet_raw.csv')
        proc=subprocess.run([str(ADMET_PY),'-c',admet_code,str(inp),str(adraw)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace')
        (run/(stem+'_admet.log')).write_text(proc.stdout+'\n'+proc.stderr,encoding='utf-8')
        if proc.returncode or not adraw.exists():raise RuntimeError('ADMET failed '+stem)
        ad=pd.read_csv(adraw)
        if len(ad)!=len(part):raise RuntimeError('ADMET row mismatch')
        partrows=[]
        for i,s in enumerate(part):
            row={'structure_key':s,'rf_pic50':float(vals[i]),'esol_mlp_log_mol_l':float(esol[i]),'parp1_score':float(parpi['P09874'].iloc[i]),'max_similarity_rf_train':max(DataStructs.BulkTanimotoSimilarity(gen.GetFingerprint(mols[i]),trainfps))}
            row.update({'admet_'+k:float(v) if pd.notna(v) else '' for k,v in ad.iloc[i].items()})
            partrows.append(row)
        atomic_csv(path,partrows,list(partrows[0]));receipt(run,stem,[inp,raw,adraw,path],ident,{'rows':len(partrows),'resources':resource()});results+=partrows
        print(json.dumps({'stage':'predict','chunk':stem,'rows':len(partrows),'resources':resource()}),flush=True)
    out=run/'predictions.csv';atomic_csv(out,results,list(results[0]));receipt(run,'predict',[out],ident,{'unique':len(results)})

def select(c,run,ident,mode):
    if verified(run,'select',ident):return
    if not verified(run,'predict',ident):raise RuntimeError('Prediction incomplete')
    if mode=='full' and not verified(run,'novelty_receipt',ident):raise RuntimeError('Full original novelty incomplete')
    norm=rows(run/'normalized.csv');pred={x['structure_key']:x for x in rows(run/'predictions.csv')}
    matched=set()
    if mode=='full':matched=set(json.loads((run/'novelty.json').read_text(encoding='utf-8'))['isomeric_matches'])
    seeds={x['candidate_id']:x for x in rows(SEEDS)}
    candidates=[];seen=set()
    for x in norm:
        key=x['structure_key'];sid=x['seed_id']
        if x['eligible']!='True' or key not in pred or key in matched or (sid,key) in seen:continue
        seen.add((sid,key));p=pred[key];s=seeds[sid]
        item={**x,**p,'delta_rf':float(p['rf_pic50'])-float(s['rf_pic50']),'delta_esol':float(p['esol_mlp_log_mol_l'])-float(s['esol_mlp_log_mol_l']),'delta_hia':float(p['admet_HIA_Hou'])-float(s['admet_HIA_Hou']),'delta_max_risk':max(float(s['admet_'+z]) for z in ('AMES','hERG','DILI'))-max(float(p['admet_'+z]) for z in ('AMES','hERG','DILI'))}
        item['strict_risk']=all(float(p['admet_'+z])<.5 for z in ('AMES','hERG','DILI'))
        item['selection_score']=item['delta_rf']+0.35*item['delta_esol']+0.25*item['delta_hia']+0.5*item['delta_max_risk']
        candidates.append(item)
    candidates.sort(key=lambda x:(not x['strict_risk'],-x['selection_score'],-float(x['tanimoto_seed']),x['structure_key']))
    cap=c['pilot_dock_per_seed'] if mode=='pilot' else c['full_dock_per_seed'];selected=[];counts={s:0 for s in seeds};scaffolds=set()
    for x in candidates:
        if counts[x['seed_id']]>=cap or x['structure_key'] in {z['structure_key'] for z in selected} or (x['seed_id'],x['scaffold']) in scaffolds:continue
        selected.append(x);counts[x['seed_id']]+=1;scaffolds.add((x['seed_id'],x['scaffold']))
    out=run/'selection.csv';atomic_csv(out,selected,list(candidates[0]) if candidates else ['structure_key']);receipt(run,'select',[out],ident,{'selected':len(selected),'rule':'strict risk first, weighted seed deltas, one per seed scaffold, lexicographic tie; no required quota','full_original_novelty_checked':verified(run,'novelty_receipt',ident)})

def dock(c,run,ident,mode):
    if verified(run,'dock',ident):return
    if not verified(run,'select',ident):raise RuntimeError('Selection incomplete')
    import c3_dock
    cfg=json.loads((ROOT/'configs/c3_docking.json').read_text(encoding='utf-8'))
    c3_dock.validate_environment(cfg)
    selected=rows(run/'selection.csv');out=[]; drun=run/'docking';drun.mkdir(exist_ok=True)
    import threading
    for i,x in enumerate(selected):
        cid=f'D2{i+1:04d}';row={'candidate_id':cid,'parent_smiles':x['structure_key'],'structure_key':x['structure_key']}
        rec=drun/'receipts'/(cid+'.json');fail=drun/'failures'/(cid+'.json')
        if rec.exists():
            r=json.loads(rec.read_text(encoding='utf-8'))
            if r['identity']!=ident or r['structure_key']!=row['structure_key'] or not c3_dock.verify_success(row,drun,ident):raise RuntimeError('Docking receipt changed '+cid)
            status='success';detail=r
        elif fail.exists() and json.loads(fail.read_text(encoding='utf-8')).get('terminal'):
            status='failed';detail=json.loads(fail.read_text(encoding='utf-8'))
        else:
            guard(c)
            try:detail=c3_dock.process(row,drun,cfg,ident,threading.Event(),set());status=detail.get('status','unknown')
            except ValueError as e:
                status='failed_3d';detail={'reason':str(e)}
                c3_dock.atomic_json(fail,{'candidate_id':cid,'identity':ident,'stage':'3d','reason':str(e),'terminal':True})
            if status=='success':detail=json.loads(rec.read_text(encoding='utf-8'))
        if status=='skipped_success':status='success';detail=json.loads(rec.read_text(encoding='utf-8'))
        if status=='not_started_resource_stop':raise RuntimeError('Docking stopped by resource guard; resume later')
        out.append({'candidate_id':cid,'seed_id':x['seed_id'],'structure_key':x['structure_key'],'status':status,'reason':detail.get('reason',''),'top1_affinity_kcal_mol':detail.get('top1',{}).get('affinity_kcal_mol',''),'top1_CNNscore':detail.get('top1',{}).get('CNNscore',''),'top1_CNNaffinity':detail.get('top1',{}).get('CNNaffinity','')})
        print(json.dumps({'stage':'dock','candidate':cid,'status':status,'resources':resource()}),flush=True)
    path=run/'docking.csv';atomic_csv(path,out,list(out[0]) if out else ['candidate_id']);receipt(run,'dock',[path],ident,{'attempted':len(out),'success':sum(x['status']=='success' for x in out)})

def summary(c,run,ident):
    if verified(run,'summary_receipt',ident):return
    if not verified(run,'dock',ident):raise RuntimeError('Docking incomplete')
    norm=rows(run/'normalized.csv');d=rows(run/'docking.csv');selected={x['structure_key']:x for x in rows(run/'selection.csv')};seeds={x['candidate_id']:x for x in rows(SEEDS)}
    final=[]
    for x in d:
        if x['status']!='success':continue
        a=selected[x['structure_key']];seed=seeds[x['seed_id']]
        item={**x,'rf_pic50':a['rf_pic50'],'esol_mlp_log_mol_l':a['esol_mlp_log_mol_l'],'admet_AMES':a['admet_AMES'],'admet_hERG':a['admet_hERG'],'admet_DILI':a['admet_DILI'],'admet_HIA_Hou':a['admet_HIA_Hou'],'scaffold':a['scaffold'],'tanimoto_seed':a['tanimoto_seed'],'max_similarity_rf_train':a['max_similarity_rf_train'],'delta_rf':a['delta_rf'],'delta_esol':a['delta_esol'],'delta_affinity_kcal_mol':float(x['top1_affinity_kcal_mol'])-float(seed['top1_affinity_kcal_mol']),'delta_CNNaffinity':float(x['top1_CNNaffinity'])-float(seed['top1_CNNaffinity']),'delta_CNNscore':float(x['top1_CNNscore'])-float(seed['top1_CNNscore'])}
        if float(x['top1_CNNscore'])<.5 or a['strict_risk']!='True' or (float(a['delta_rf'])<=0 and float(a['delta_esol'])<=0):continue
        item['priority_score']=float(a['selection_score'])+0.2*item['delta_CNNaffinity']
        final.append(item)
    final.sort(key=lambda x:(-x['priority_score'],x['candidate_id']))
    final=final[:5]
    finalpath=run/'final_candidates.csv';atomic_csv(finalpath,final,list(final[0]) if final else ['candidate_id','seed_id','structure_key'])
    v={'status':'complete_pipeline','generation_attempts':len(norm),'valid':sum(x['valid']=='True' for x in norm),'unique':len({x['structure_key'] for x in norm if x['structure_key']}),'eligible_unique':len({x['structure_key'] for x in norm if x['eligible']=='True'}),'predicted':len(rows(run/'predictions.csv')),'dock_attempted':len(d),'dock_success':sum(x['status']=='success' for x in d),'final_candidates':len(final),'final_rule':'CNNscore>=0.5, all three predicted risks<0.5, RF or ESOL improves, highest seed-relative priority, max 5; inspect trade-offs individually','full_original_novelty_complete':verified(run,'novelty_receipt',ident),'resources':resource()}
    path=run/'summary.json';atomic_json(path,v);receipt(run,'summary_receipt',[path,finalpath],ident)

def main():
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['pilot','full']);a.add_argument('stage',choices=STAGES+['all','novelty','status']);a.add_argument('--max-new',type=int,default=0);x=a.parse_args()
    c,run,seeds,ident=config(x.mode)
    if x.stage=='status':
        print(json.dumps({'mode':x.mode,'identity':ident,'stages':{s:verified(run,'summary_receipt' if s=='summary' else s,ident) for s in STAGES},'novelty':verified(run,'novelty_receipt',ident),'resources':resource()},indent=2));return
    if x.stage=='novelty':novelty(c,run,ident);return
    work=STAGES if x.stage=='all' else [x.stage]
    for stage in work:
        t=time.monotonic()
        if stage=='generate':generate(c,run,seeds,ident,x.mode,x.max_new)
        elif stage=='qc':qc(c,run,seeds,ident,x.mode)
        elif stage in ('select','dock'):globals()[stage](c,run,ident,x.mode)
        else:globals()[stage](c,run,ident)
        if not verified(run,'summary_receipt' if stage=='summary' else 'novelty_receipt' if stage=='novelty' else stage,ident):raise RuntimeError(stage+' did not complete; resume with same command')
        print(json.dumps({'stage':stage,'complete':True,'elapsed_s':round(time.monotonic()-t,2),'resources':resource()}),flush=True)

if __name__=='__main__':main()
