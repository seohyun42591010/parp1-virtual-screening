import json,csv,math,collections,re,statistics
from pathlib import Path
import numpy as np,pandas as pd
from rdkit import Chem,RDLogger
from rdkit.Chem.MolStandardize import rdMolStandardize
from rdkit.Chem.Scaffolds import MurckoScaffold
from sklearn.model_selection import GroupShuffleSplit
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
RDLogger.DisableLog('rdApp.*')
R=Path('experiment/activity/b1');O=Path('experiment/b1');F=Path('experiment/figures/b1');F.mkdir(parents=True,exist_ok=True)
raw=[json.loads(l) for l in (R/'parp1_activity_raw.jsonl').open(encoding='utf-8')]
# Conservative biochemical subset: single-protein BAO and explicit protein/enzyme wording; ambiguous origin excluded.
protein=re.compile(r'recombinant|purified|catalytic domain|full.length|enzyme|PARP.?1 activity',re.I)
cell=re.compile(r'cell.based|cellular|cells treated|in (?:hela|mcf|a549|hek|ht29) cells',re.I)
counts=collections.Counter();out=[]
for r in raw:
 reason=None
 if r.get('bao_label')!='single protein format':reason='non_single_protein_format'
 elif cell.search(r.get('assay_description') or ''):reason='cellular_description'
 elif not protein.search(r.get('assay_description') or ''):reason='ambiguous_protein_assay'
 elif r.get('data_validity_comment'):reason='data_validity_flag'
 elif r.get('potential_duplicate'):reason='potential_duplicate'
 elif not r.get('canonical_smiles'):reason='missing_smiles'
 else:
  try:
   v=float(r['standard_value']);assert math.isfinite(v) and v>0
   m=Chem.MolFromSmiles(r['canonical_smiles']);assert m is not None
   m=rdMolStandardize.FragmentParent(m);m=rdMolStandardize.Uncharger().uncharge(m)
   smi=Chem.MolToSmiles(m,isomericSmiles=True);assert smi
   scaffold=Chem.MolToSmiles(MurckoScaffold.GetScaffoldForMol(m),isomericSmiles=True)
  except Exception:reason='invalid_value_or_structure'
 if reason:counts[reason]+=1;out.append({'activity_id':r['activity_id'],'reason':reason});continue
 r['parent_smiles']=smi;r['scaffold']=scaffold;r['scaffold_group']=scaffold if scaffold else 'ACYCLIC:'+smi;r['pIC50']=9-math.log10(v)
 counts['eligible_activity']+=1;out.append({'activity_id':r['activity_id'],'reason':'eligible'})
with (R/'excluded_reasons.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=['activity_id','reason']);w.writeheader();w.writerows(out)
(R/'eligible_activities.jsonl').write_text(''.join(json.dumps(r)+'\n' for r,o in zip(raw,out) if o['reason']=='eligible'),encoding='utf-8')
eligible=[r for r,o in zip(raw,out) if o['reason']=='eligible']; groups=collections.defaultdict(list)
for r in eligible:groups[r['parent_smiles']].append(r)
clean=[];conflict=0
for smi,rs in groups.items():
 vals=[x['pIC50'] for x in rs];spread=max(vals)-min(vals)
 if spread>1:conflict+=1;continue
 x=rs[0];clean.append({'smiles':smi,'molecule_chembl_ids':';'.join(sorted(set(z['molecule_chembl_id'] for z in rs))),'activity_ids':';'.join(str(z['activity_id']) for z in rs),'pIC50':statistics.median(vals),'measurement_count':len(vals),'pIC50_min':min(vals),'pIC50_max':max(vals),'pIC50_range':spread,'scaffold':x['scaffold'],'scaffold_group':x['scaffold_group'],'class_ge6':int(statistics.median(vals)>=6)})
df=pd.DataFrame(clean).sort_values('smiles').reset_index(drop=True);assert len(df)>0
g=df.scaffold_group;tr,te=next(GroupShuffleSplit(n_splits=1,test_size=.1,random_state=42).split(df,groups=g));rest=df.iloc[tr];tr2,va2=next(GroupShuffleSplit(n_splits=1,test_size=1/9,random_state=42).split(rest,groups=rest.scaffold_group));df['split']='test';df.loc[tr[tr2],'split']='train';df.loc[tr[va2],'split']='val';assert df.groupby('scaffold_group').split.nunique().max()==1
for split in ('train','val','test'):df[df.split==split].to_csv(R/f'parp1_{split}.csv',index=False)
df.to_csv(R/'parp1_curated.csv',index=False)
with (O/'filter_counts.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['stage_or_reason','count']);w.writerow(['raw',len(raw)]);w.writerows(sorted(counts.items()));w.writerow(['unique_parent_before_conflict',len(groups)]);w.writerow(['conflicted_parent_excluded',conflict]);w.writerow(['curated_unique',len(df)])
fig,axs=plt.subplots(1,2,figsize=(10,4));axs[0].hist(df.pIC50,bins=25);axs[0].set(xlabel='pIC50',ylabel='Compounds');axs[1].bar(df.split.value_counts().index,df.split.value_counts().values);axs[1].set(ylabel='Compounds',xlabel='Split');fig.tight_layout();fig.savefig(F/'data_distribution.png',dpi=170);plt.close(fig)
metrics={'raw_activities':len(raw),'filters':dict(counts),'eligible_activities':len(eligible),'unique_parent_before_conflict':len(groups),'conflicted_parents_excluded':conflict,'curated_unique_compounds':len(df),'unique_scaffold_groups':df.scaffold_group.nunique(),'split_counts':df.split.value_counts().to_dict(),'split_active_ge6':df.groupby('split').class_ge6.sum().to_dict(),'scaffold_leakage':False,'active_ge6':int(df.class_ge6.sum()),'inactive_lt6':int((1-df.class_ge6).sum()),'label_note':'pIC50>=6 on IC50 only; upstream PARPi labels may use other endpoints'}
(O/'curation_metrics.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8');print(json.dumps(metrics))
