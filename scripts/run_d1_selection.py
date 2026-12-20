"""Deterministic D-1 analysis from validated C-3 successes; no inference or docking."""
import hashlib, json, math, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import AllChem, Draw, rdMolDescriptors
from rdkit.Chem.Scaffolds import MurckoScaffold
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

RDLogger.DisableLog('rdApp.*')
R=Path(__file__).resolve().parents[1]; O=R/'experiment/d1'; F=R/'experiment/figures/d1'; D=R/'experiment/docking/d1'
for p in (O,F,D):p.mkdir(parents=True,exist_ok=True)
C=json.loads((R/'configs/d1_selection.json').read_text(encoding='utf8'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def js(n,x):(O/n).write_text(json.dumps(x,indent=2,ensure_ascii=False),encoding='utf8')
paths={'integrated_top1_csv':R/'experiment/docking/c3/full/integrated_top1.csv','candidates_2000_csv':R/'experiment/activity/c3/candidates_2000.csv','c2_predictions_csv':R/'experiment/activity/c2/full/predictions.csv'}
assert all(sha(p)==C['input_sha256'][k] for k,p in paths.items())
audit=json.loads((R/'experiment/c3_1/validation.json').read_text());assert audit['status']=='passed' and audit['success']==1159 and audit['integrated_sha256']==sha(paths['integrated_top1_csv'])
d=pd.read_csv(paths['integrated_top1_csv']);s=pd.read_csv(R/'experiment/c3_1/candidate_status.csv')
assert len(d)==1159 and d.candidate_id.is_unique and d.structure_key.is_unique
assert len(s)==2000 and s.candidate_id.is_unique
ss=s[s.success].copy();assert set(ss.candidate_id)==set(d.candidate_id)
join=d.merge(ss[['candidate_id','structure_key','MW','LogP','RotBonds','TPSA']],on=['candidate_id','structure_key'],how='left',validate='one_to_one')
# Reconcile the carried-through prediction columns against the original 30,000-row C-2 file.
c2cols=['parent_smiles','rf_pic50','esol_mlp_log_mol_l','admet_HIA_Hou','admet_AMES','admet_hERG','admet_DILI','parp1_score']
c2=pd.read_csv(paths['c2_predictions_csv'],usecols=c2cols)
assert len(c2)==30000 and c2.parent_smiles.is_unique
check=join[['candidate_id','structure_key']+c2cols[1:]].merge(c2,left_on='structure_key',right_on='parent_smiles',how='left',validate='one_to_one',suffixes=('_c3','_c2'))
assert len(check)==1159 and check.parent_smiles.notna().all()
for col in c2cols[1:]:assert np.allclose(check[col+'_c3'],check[col+'_c2'],rtol=0,atol=1e-7),col
need=['rf_pic50','top1_CNNaffinity','top1_affinity_kcal_mol','top1_CNNscore','esol_mlp_log_mol_l','admet_HIA_Hou','admet_AMES','admet_hERG','admet_DILI','MW','LogP','RotBonds','TPSA']
for k in need:join[k]=pd.to_numeric(join[k],errors='coerce')
bad=~np.isfinite(join[need].to_numpy(float)).all(axis=1)
assert not bad.any(),join.loc[bad,'candidate_id'].tolist()
assert join[['admet_AMES','admet_hERG','admet_DILI','admet_HIA_Hou','top1_CNNscore']].ge(0).all().all()
assert join[['admet_AMES','admet_hERG','admet_DILI','admet_HIA_Hou','top1_CNNscore']].le(1).all().all()
assert join.parp1_score.between(0,1).all()
for cid in join.candidate_id:
 rec=json.loads((R/f'experiment/docking/c3/full/receipts/{cid}.json').read_text())
 assert rec['structure_key']==join.loc[join.candidate_id==cid,'structure_key'].iat[0] and rec['pose_count']==9
 assert sha(R/f'experiment/docking/c3/full/poses/{cid}.sdf')==rec['output_sha256']
 assert sha(R/f'experiment/docking/c3/full/pose_scores/{cid}.csv')==rec['pose_scores_sha256']
for col,dirn in C['direction'].items():
 join['pct_'+col]=join[col].rank(method='average',pct=True,ascending=(dirn=='higher')) if dirn=='higher' else join[col].rank(method='average',pct=True,ascending=False)
# For lower-is-better, descending values receive the lower percentile.
join['toxicity_favorable']=join[['pct_admet_AMES','pct_admet_hERG','pct_admet_DILI']].mean(axis=1)
join['max_toxicity_raw']=join[['admet_AMES','admet_hERG','admet_DILI']].max(axis=1)
join['strict_low_predicted_risk']=join.max_toxicity_raw.lt(.5)
join['pose_priority']=join.top1_CNNscore.ge(.5)
for name,w in C['weights'].items():
 assert math.isclose(sum(w.values()),1,abs_tol=1e-10)
 join['score_'+name]=sum(join['toxicity_favorable']*wt if k=='toxicity_favorable' else join['pct_'+k]*wt for k,wt in w.items())
 order=join.sort_values(['score_'+name,'top1_CNNaffinity','rf_pic50','candidate_id'],ascending=[False,False,False,True]).candidate_id
 join['rank_'+name]=join.candidate_id.map({cid:i+1 for i,cid in enumerate(order)})
join['rank_min']=join[['rank_base','rank_activity','rank_toxicity']].min(axis=1);join['rank_max']=join[['rank_base','rank_activity','rank_toxicity']].max(axis=1)
join['rank_range']=join.rank_max-join.rank_min
# Exact Pareto front over five fixed raw directions (no heuristic label).
a=join[['rf_pic50','top1_CNNaffinity','esol_mlp_log_mol_l','admet_HIA_Hou']].to_numpy(float)
a=np.column_stack([a,-join.max_toxicity_raw.to_numpy(float)])
pareto=np.ones(len(join),dtype=bool)
for i in range(len(join)):
 if pareto[i]:
  pareto[i]=not np.any(np.all(a>=a[i],axis=1)&np.any(a>a[i],axis=1))
join['pareto_nondominated']=pareto
join=join.sort_values('rank_base').reset_index(drop=True)
join.to_csv(O/'ranking_all.csv',index=False)
eligible=join[join.pose_priority]
short=eligible.head(100).copy();short.to_csv(O/'shortlist_100.csv',index=False)
# Add best strict candidates to review when outside the score top 30.
review=pd.concat([short.head(25),eligible[eligible.strict_low_predicted_risk].head(5)]).drop_duplicates('candidate_id').sort_values('rank_base').head(30)
review.to_csv(O/'review_30.csv',index=False)
sen=[]
for n in ['activity','toxicity']:
 rho=spearmanr(join.rank_base,join['rank_'+n]).statistic
 for k in [20,50,100]:
  sen.append({'scenario':n,'spearman_rank_vs_base':rho,'top_n':k,'overlap':len(set(join.nsmallest(k,'rank_base').candidate_id)&set(join.nsmallest(k,'rank_'+n).candidate_id))})
pd.DataFrame(sen).to_csv(O/'rank_sensitivity.csv',index=False)
thresholds=[]
for t in [.3,.5,.7]:
 x=join[join.max_toxicity_raw<t]
 thresholds.append({'raw_threshold_all_three_below':t,'all_n':len(x),'pose_priority_n':int(x.pose_priority.sum()),'top20_base_overlap':len(set(x.candidate_id)&set(join.head(20).candidate_id))})
js('risk_threshold_sensitivity.json',thresholds)
# Molecular diversity and reference/train overlap.
fp=lambda m:AllChem.GetMorganGenerator(radius=2,fpSize=2048,includeChirality=True).GetFingerprint(m)
mols={r.candidate_id:Chem.MolFromSmiles(r.parent_smiles) for r in join.itertuples()}
assert all(mols.values())
fps={k:fp(v) for k,v in mols.items()}
train=pd.read_csv(R/'experiment/activity/b1/parp1_train.csv');allcur=pd.read_csv(R/'experiment/activity/b1/parp1_curated.csv')
tfps=[fp(Chem.MolFromSmiles(x)) for x in train.smiles];cfps=[fp(Chem.MolFromSmiles(x)) for x in allcur.smiles]
def maxsim(f,ref):return max(DataStructs.BulkTanimotoSimilarity(f,ref))
# Final rule: top strict-risk, score and pose eligible, distinct scaffolds and similarity <0.85.
pool=pd.concat([eligible[eligible.strict_low_predicted_risk],eligible[~eligible.strict_low_predicted_risk]]).drop_duplicates('candidate_id')
selected=[];scaff={};decisions=[]
for row in pool.itertuples():
 if len(selected)>=8:break
 if not row.strict_low_predicted_risk and sum(not x.strict_low_predicted_risk for x in selected)>=2:continue
 key=row.scaffold_group if isinstance(row.scaffold_group,str) and row.scaffold_group else 'EMPTY_'+row.candidate_id
 sim=max((DataStructs.TanimotoSimilarity(fps[row.candidate_id],fps[x.candidate_id]) for x in selected),default=0)
 if scaff.get(key,0)>=2 or sim>=.85:continue
 selected.append(row);scaff[key]=scaff.get(key,0)+1
final=join[join.candidate_id.isin([x.candidate_id for x in selected])].sort_values('rank_base').copy()
final['max_similarity_selected']=final.candidate_id.map({x.candidate_id:max((DataStructs.TanimotoSimilarity(fps[x.candidate_id],fps[y.candidate_id]) for y in selected if y.candidate_id!=x.candidate_id),default=0) for x in selected})
final['max_similarity_train_570']=final.candidate_id.map(lambda k:maxsim(fps[k],tfps))
final['max_similarity_curated_570']=final.candidate_id.map(lambda k:maxsim(fps[k],cfps))
final['exact_train_overlap']=final.max_similarity_train_570.eq(1)
final['exact_curated_overlap']=final.max_similarity_curated_570.eq(1)
final['selection_reason']=final.apply(lambda x:('strict predicted risk; ' if x.strict_low_predicted_risk else 'activity comparator with toxicity flag; ')+f'base rank {int(x.rank_base)}, CNNscore {x.top1_CNNscore:.3f}, distinct scaffold',axis=1)
final.to_csv(O/'final_candidates.csv',index=False)
assert len(final)<=10 and final.candidate_id.is_unique and all(final.top1_CNNscore>=.5)
seeds=final[final.strict_low_predicted_risk].drop_duplicates('scaffold_group').head(3).copy()
seeds['improvement_goal']='retain predicted activity; lower predicted toxicity and improve ESOL solubility where feasible'
seeds['limitations']='unverified activity/safety; no REINVENT4 run'
seeds.to_csv(O/'reinvent_seed_candidates.csv',index=False)
# Include reference prediction values but never include reference rows in the ranking population.
refs=pd.read_csv(R/'experiment/c2_1/reference_comparison.csv')
refs['group']='reference';refs['docking_status']='not_run_D1';refs['top1_affinity_kcal_mol']=np.nan;refs['top1_CNNscore']=np.nan;refs['top1_CNNaffinity']=np.nan;refs['rank_base']=np.nan
refs['scaffold_group']=refs.canonical_smiles.map(lambda x:Chem.MolToSmiles(MurckoScaffold.GetScaffoldForMol(Chem.MolFromSmiles(x))) if x else '')
refs['reason_missing_docking']='pending same-condition GNINA reference run'
comparison=pd.concat([final.rename(columns={'candidate_id':'compound_id','parent_smiles':'canonical_smiles','parp1_score':'parp1_activity_score'}),refs],ignore_index=True)
comparison.to_csv(O/'reference_comparison.csv',index=False)
val={'status':'passed','population':len(join),'excluded_missing_or_nonfinite':int(bad.sum()),'pose_priority_n':len(eligible),'strict_risk_n':int(join.strict_low_predicted_risk.sum()),'pareto_n':int(pareto.sum()),'shortlist_n':len(short),'review_n':len(review),'final_n':len(final),'seed_n':len(seeds),'input_sha256':C['input_sha256'],'ranking_sha256':sha(O/'ranking_all.csv'),'final_ids':final.candidate_id.tolist(),'score_direction_check':{k:C['direction'][k] for k in C['direction']},'all_success_pose_receipts_rechecked':1159}
js('validation.json',val)
js('report_context.json',{'counts':{'source_rows':2897819,'scored_unique':2404139,'c2_shortlist':30000,'c3_targets':2000,'c3_success':1159,'c3_fail':841,'B_success':647,'C_success':512,'C1_PARPI_top_ties':191371,'fail_only_scaffolds':701},'limitations':['RF test RMSE 1.006; Chemprop 1.304 and no full C2 comparison','ADMET predictions not measured safety','C3 success cohort nonrandom; single receptor and seed','No experimental target activity','C1 score ties and prescreen restriction'],'gnina_official':'https://github.com/gnina/gnina','version':sys.version})
# Figures using only existing values.
fig,ax=plt.subplots(figsize=(8,4));ax.bar(['raw','eligible','C2','C3 targets','C3 successes'],[2897819,2404139,30000,2000,1159]);ax.set_yscale('log');ax.set_ylabel('Compounds (log scale)');ax.text(3.3,3000,'841 C3 failures');fig.tight_layout();fig.savefig(F/'01_funnel.png',dpi=200);plt.close(fig)
fig,axes=plt.subplots(1,3,figsize=(12,3.5));
for ax,col in zip(axes,['top1_CNNscore','top1_CNNaffinity','max_toxicity_raw']):
 ax.boxplot([join.loc[join.group==g,col] for g in ['B','C']],tick_labels=['B n=647','C n=512'],showfliers=False);ax.set_title(col)
fig.tight_layout();fig.savefig(F/'02_group_comparison.png',dpi=200);plt.close(fig)
fig,ax=plt.subplots(figsize=(7,4));ax.scatter(join.rf_pic50,join.max_toxicity_raw,c=np.where(join.pareto_nondominated,'#d55e00','#4477aa'),s=9,alpha=.5);ax.set(xlabel='RF predicted pIC50 (higher favorable)',ylabel='Max raw toxicity probability (lower favorable)');fig.tight_layout();fig.savefig(F/'03_tradeoff_pareto.png',dpi=200);plt.close(fig)
fig,ax=plt.subplots(figsize=(5,5));ax.scatter(join.rank_base,join.rank_activity,s=8,alpha=.35,label='activity');ax.scatter(join.rank_base,join.rank_toxicity,s=8,alpha=.35,label='toxicity');ax.plot([1,1159],[1,1159],'k--',lw=.5);ax.set(xlabel='Base rank',ylabel='Scenario rank');ax.legend();fig.tight_layout();fig.savefig(F/'04_rank_sensitivity.png',dpi=200);plt.close(fig)
fig,axes=plt.subplots(2,3,figsize=(12,6));
for ax,col in zip(axes.flat,['rf_pic50','top1_CNNscore','top1_CNNaffinity','esol_mlp_log_mol_l','admet_HIA_Hou','max_toxicity_raw']):
 ax.bar(final.candidate_id,final[col]);ax.set_title(col);ax.tick_params(axis='x',rotation=75,labelsize=7)
fig.tight_layout();fig.savefig(F/'05_final_features.png',dpi=200);plt.close(fig)
Draw.MolsToGridImage([mols[x] for x in final.candidate_id],molsPerRow=4,subImgSize=(300,230),legends=[f'{x} rank {int(r)}' for x,r in zip(final.candidate_id,final.rank_base)]).save(str(F/'06_final_structures.png'))
print(json.dumps(val))
