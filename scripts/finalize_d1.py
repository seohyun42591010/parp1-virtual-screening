"""Document manual review, reference comparison, pose contacts and D-1 report."""
import hashlib,json,math,sys,time
from pathlib import Path
import numpy as np,pandas as pd
from scipy.spatial.distance import cdist
from rdkit import Chem,DataStructs,RDLogger
from rdkit.Chem import AllChem,Draw
from rdkit.Chem.Scaffolds import MurckoScaffold
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
RDLogger.DisableLog('rdApp.*')
R=Path(__file__).resolve().parents[1];O=R/'experiment/d1';F=R/'experiment/figures/d1';D=R/'experiment/docking/d1'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,obj):(O/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
d=pd.read_csv(O/'ranking_all.csv');base=json.loads((O/'validation.json').read_text());assert sha(O/'ranking_all.csv')==base['ranking_sha256']
ref=json.loads((D/'reference_results.json').read_text());assert all(k in ref for k in ['OLAPARIB','NIRAPARIB','RUCAPARIB','TALAZOPARIB'])
assert all(x['status']=='success' for k,x in ref.items() if k!='OLAPARIB')
# Separate low-risk review can reach outside the overall score top 100.
eligible=d[d.pose_priority];strict=eligible[eligible.strict_low_predicted_risk]
review=pd.concat([strict.head(20),strict[strict.group=='C'].head(10)]).drop_duplicates('candidate_id').sort_values('rank_base')
review.to_csv(O/'review_30.csv',index=False)
strict.head(100).to_csv(O/'strict_shortlist_100.csv',index=False)
# Scientific review of the frozen rank: avoid near-zero HIA and weak affinity examples.
ids=['C3B0014','C3B0019','C3B0751','C3C0238','C3C0251','C3C0277']
assert set(ids).issubset(set(review.candidate_id))
final=d[d.candidate_id.isin(ids)].sort_values('rank_base').copy();assert len(final)==6
notes={
 'C3B0014':'Base #1 and all scenarios top 4; high CNNscore 0.938, HIA 0.972 and all three risk predictions <0.5.',
 'C3B0019':'RF 7.054, HIA 0.972 and low predicted DILI 0.016; CNNscore 0.659 limits pose confidence.',
 'C3B0751':'Affinity -10.012, CNNscore 0.803 and CNNaffinity 7.317; lower RF 6.893 and ESOL -3.928 than leading B candidate.',
 'C3C0238':'C comparator with Affinity -11.157 and CNNaffinity 7.459; HIA 0.509 is borderline and scenario ranks are less stable.',
 'C3C0251':'C comparator with Affinity -12.100, CNNscore 0.848 and HIA 0.989; RF 6.741 and activity-scenario rank 295 are weaker.',
 'C3C0277':'C comparator with Affinity -12.546 and CNNscore 0.920; HIA 0.538 and activity-scenario rank 380 warrant caution.'}
final['selection_reason']=final.candidate_id.map(notes)
gen=AllChem.GetMorganGenerator(radius=2,fpSize=2048,includeChirality=True)
mol={x.candidate_id:Chem.MolFromSmiles(x.parent_smiles) for x in final.itertuples()};fps={k:gen.GetFingerprint(v) for k,v in mol.items()}
tfps=[gen.GetFingerprint(Chem.MolFromSmiles(x)) for x in pd.read_csv(R/'experiment/activity/b1/parp1_train.csv').smiles]
cfps=[gen.GetFingerprint(Chem.MolFromSmiles(x)) for x in pd.read_csv(R/'experiment/activity/b1/parp1_curated.csv').smiles]
final['max_similarity_selected']=final.candidate_id.map(lambda k:max([DataStructs.TanimotoSimilarity(fps[k],v) for o,v in fps.items() if o!=k]))
final['max_similarity_train_570']=final.candidate_id.map(lambda k:max(DataStructs.BulkTanimotoSimilarity(fps[k],tfps)))
final['max_similarity_curated_570']=final.candidate_id.map(lambda k:max(DataStructs.BulkTanimotoSimilarity(fps[k],cfps)))
final['exact_train_overlap']=final.max_similarity_train_570.ge(1-1e-12)
final['exact_curated_overlap']=final.max_similarity_curated_570.ge(1-1e-12)
assert not final.exact_curated_overlap.any() and final.scaffold_group.nunique()==6 and final.max_similarity_selected.max()<.85
final.to_csv(O/'final_candidates.csv',index=False)
pd.DataFrame([{'CNNscore_priority_threshold':t,'eligible_n':int(d.top1_CNNscore.ge(t).sum()),'strict_risk_eligible_n':int((d.top1_CNNscore.ge(t)&d.strict_low_predicted_risk).sum())} for t in [.3,.5,.7]]).to_csv(O/'pose_threshold_sensitivity.csv',index=False)
pose_ranges=[]
for x in final.itertuples():
 poses=pd.read_csv(R/f'experiment/docking/c3/full/pose_scores/{x.candidate_id}.csv')
 assert len(poses)==9 and poses.pose.tolist()==list(range(1,10))
 pose_ranges.append({'candidate_id':x.candidate_id,'pose_count':9,'top1_is_best_CNNscore':bool(poses.CNNscore.iat[0]>=poses.CNNscore.max()-1e-8),'top1_is_best_affinity':bool(poses.affinity_kcal_mol.iat[0]<=poses.affinity_kcal_mol.min()+1e-8),'top1_is_best_CNNaffinity':bool(poses.CNNaffinity.iat[0]>=poses.CNNaffinity.max()-1e-8),'affinity_range_kcal_mol':float(poses.affinity_kcal_mol.max()-poses.affinity_kcal_mol.min()),'CNNscore_range':float(poses.CNNscore.max()-poses.CNNscore.min()),'CNNaffinity_range':float(poses.CNNaffinity.max()-poses.CNNaffinity.min())})
pd.DataFrame(pose_ranges).to_csv(O/'pose_score_ranges.csv',index=False)
seeds=final[final.candidate_id.isin(['C3B0014','C3B0751','C3C0251'])].copy()
seeds['improvement_goal']=seeds.candidate_id.map({'C3B0014':'maintain predicted activity; reduce hERG 0.312 and improve ESOL -3.55','C3B0751':'maintain docking scores; improve ESOL -3.93 and lower hERG 0.314','C3C0251':'maintain pose scores; improve RF predicted activity and reduce AMES 0.313'})
seeds['limitations']='hypothesis only; predicted values and structure edits require revalidation; REINVENT4 not run'
seeds.to_csv(O/'reinvent_seed_candidates.csv',index=False)
refs=pd.read_csv(R/'experiment/c2_1/reference_comparison.csv');refs['group']='reference';refs['candidate_id']=refs.compound_id;refs['parent_smiles']=refs.canonical_smiles
refs['parp1_score']=refs.parp1_activity_score
refs['scaffold_group']=refs.canonical_smiles.map(lambda s:Chem.MolToSmiles(MurckoScaffold.GetScaffoldForMol(Chem.MolFromSmiles(s))))
refs['chembl_id']=pd.NA
for c in ['top1_affinity_kcal_mol','top1_CNNscore','top1_CNNaffinity']:refs[c]=refs.compound_id.map({k:v['top1'][{'top1_affinity_kcal_mol':'affinity_kcal_mol','top1_CNNscore':'CNNscore','top1_CNNaffinity':'CNNaffinity'}[c]] for k,v in ref.items()})
refs['rank_base']=np.nan;refs['docking_status']=refs.compound_id.map({k:v['status'] for k,v in ref.items()});refs['docking_input_type']=refs.compound_id.map(lambda k:'A3 prepared Olaparib crystal redock input' if k=='OLAPARIB' else 'C3 separately prepared reference input')
refs['reference_input_sha256']=refs.compound_id.map({x['compound_id']:x['sha256'] for x in json.loads((R/'experiment/activity/c3/reference_preparation/reference_manifest.json').read_text())['references']})
refsmiles=refs.set_index('compound_id').canonical_smiles.to_dict();ref_fp={k:gen.GetFingerprint(Chem.MolFromSmiles(s)) for k,s in refsmiles.items()}
refs['exact_train_overlap']=refs.compound_id.map(lambda k:max(DataStructs.BulkTanimotoSimilarity(ref_fp[k],tfps))>=1-1e-12)
final['max_similarity_reference_4']=final.candidate_id.map(lambda k:max(DataStructs.BulkTanimotoSimilarity(fps[k],list(ref_fp.values()))))
final.to_csv(O/'final_candidates.csv',index=False)
final['docking_status']='validated_C3_success'
final['docking_input_type']='C3 prepared candidate input'
allrows=pd.concat([final,refs],ignore_index=True,sort=False)
comparison_cols=['candidate_id','chembl_id','parent_smiles','group','rf_pic50','parp1_score','esol_mlp_log_mol_l','admet_HIA_Hou','admet_AMES','admet_hERG','admet_DILI','top1_affinity_kcal_mol','top1_CNNscore','top1_CNNaffinity','rank_base','scaffold_group','exact_train_overlap','docking_status','docking_input_type']
allrows[comparison_cols].to_csv(O/'reference_comparison.csv',index=False)
ref_validation=[]
for k,v in ref.items():
 path=R/v['output_sdf'];assert sha(path)==v['output_sha256']
 inp=R/next(x['input_sdf'] for x in json.loads((R/'experiment/activity/c3/reference_preparation/reference_manifest.json').read_text())['references'] if x['compound_id']==k)
 im=next(iter(Chem.SDMolSupplier(str(inp),removeHs=True)));om=next(iter(Chem.SDMolSupplier(str(path),removeHs=True)))
 assert im and om and im.GetNumHeavyAtoms()==om.GetNumHeavyAtoms()
 assert Chem.MolToSmiles(im)==Chem.MolToSmiles(om)
 ref_validation.append({'compound_id':k,'input_sha256':sha(inp),'pose_sha256':sha(path),'input_heavy_atoms':im.GetNumHeavyAtoms(),'output_heavy_atoms':om.GetNumHeavyAtoms(),'exact_isomeric_structure_match':True,'status':v['status'],'top1':v['top1'],'elapsed_s':v['elapsed_s']})
write('reference_docking_validation.json',ref_validation)
# Native coordinate inspection: 4-Angstrom heavy atom contacts, no hydrogen-bond label.
rec=Chem.MolFromPDBFile(str(R/'data/reference/7kk4/receptor_chain_A.pdb'),removeHs=False,sanitize=False)
crystal=next(iter(Chem.SDMolSupplier(str(R/'data/reference/7kk4/olaparib_crystal_A.sdf'),removeHs=True)))
assert rec and crystal
ra=[a for a in rec.GetAtoms() if a.GetAtomicNum()>1];rc=np.array([rec.GetConformer().GetAtomPosition(a.GetIdx()) for a in ra]);
ca=[a for a in crystal.GetAtoms() if a.GetAtomicNum()>1];cc=np.array([crystal.GetConformer().GetAtomPosition(a.GetIdx()) for a in ca]);crystal_centroid=cc.mean(axis=0)
pose_rows=[]
for cid in ['C3B0014','C3C0251','C3C0277']:
 p=R/f'experiment/docking/c3/full/poses/{cid}.sdf';m=next(iter(Chem.SDMolSupplier(str(p),removeHs=True)))
 la=[a for a in m.GetAtoms() if a.GetAtomicNum()>1];lc=np.array([m.GetConformer().GetAtomPosition(a.GetIdx()) for a in la]);dist=cdist(lc,rc);ix=np.where(dist<=4)
 contacts={}
 for i,j in zip(*ix):
  ri=ra[j].GetPDBResidueInfo()
  if ri:
   key=f'{ri.GetChainId()}:{ri.GetResidueName().strip()}{ri.GetResidueNumber()}'
   contacts[key]=min(float(dist[i,j]),contacts.get(key,1e6))
 row={'candidate_id':cid,'top1_sdf_sha256':sha(p),'heavy_atom_contacts_4A':int(len(ix[0])),'contact_residue_count':len(contacts),'contact_residues_min_distance_A':dict(sorted(contacts.items(),key=lambda z:z[1])[:20]),'min_receptor_heavy_distance_A':float(dist.min()),'severe_clash_pairs_below_1_5A':int((dist<1.5).sum()),'ligand_centroid_distance_to_crystal_olaparib_A':float(np.linalg.norm(lc.mean(axis=0)-crystal_centroid))}
 pose_rows.append(row)
 fig,ax=plt.subplots(figsize=(6,5));near=rc[np.min(cdist(rc,lc),axis=1)<=6];ax.scatter(near[:,0],near[:,1],s=6,c='gray',alpha=.4,label='receptor heavy atoms within 6 Å');ax.scatter(cc[:,0],cc[:,1],s=12,c='orange',alpha=.6,label='crystal Olaparib');ax.scatter(lc[:,0],lc[:,1],s=18,c='blue',label=cid);ax.set(xlabel='x (Å)',ylabel='y (Å)',title=f'{cid} native coordinates, xy projection');ax.axis('equal');ax.legend(fontsize=7);fig.tight_layout();fig.savefig(F/f'07_pose_{cid}.png',dpi=200);plt.close(fig)
write('pose_contact_review.json',{'method':'heavy atoms within 4.0 Å, unaligned native receptor/ligand coordinates; severe clash <1.5 Å; xy visualization is projection, not H-bond analysis','rows':pose_rows})
Draw.MolsToGridImage([mol[x] for x in final.candidate_id],molsPerRow=3,subImgSize=(330,240),legends=[f'{x} rank {int(r)}' for x,r in zip(final.candidate_id,final.rank_base)]).save(str(F/'06_final_structures.png'))
fig,axes=plt.subplots(2,3,figsize=(12,6))
for ax,col in zip(axes.flat,['rf_pic50','top1_CNNscore','top1_CNNaffinity','esol_mlp_log_mol_l','admet_HIA_Hou','max_toxicity_raw']):
 ax.bar(final.candidate_id,final[col]);ax.set_title(col);ax.tick_params(axis='x',rotation=70,labelsize=7)
fig.tight_layout();fig.savefig(F/'05_final_features.png',dpi=200);plt.close(fig)
v=json.loads((O/'validation.json').read_text());v.update({'review_n':len(review),'final_n':len(final),'seed_n':len(seeds),'final_ids':final.candidate_id.tolist(),'final_sha256':sha(O/'final_candidates.csv'),'reference_docked':4,'reference_mode':'Olaparib A3 reuse; other three D1 same settings','pose_contacts_reviewed':3,'final_scaffolds':final.scaffold_group.nunique(),'max_final_pairwise_tanimoto':float(final.max_similarity_selected.max())});write('validation.json',v)
reason=['# D-1 최종 선정 근거','',f'고정한 순위 규칙: `configs/d1_selection.json`. 1,159개 중 유효 1,159개, CNNscore ≥0.5 우선군 {int(d.pose_priority.sum())}개, 전체 상위 100개, strict-risk 별도 검토 100개, 상세 검토 {len(review)}개, 최종 6개.','','| ID | 그룹 | 기본/활성/독성 순위 | 근거와 한계 |','|---|---|---|---|']
for x in final.itertuples():reason.append(f'| {x.candidate_id} | {x.group} | {x.rank_base}/{x.rank_activity}/{x.rank_toxicity} | {notes[x.candidate_id]} |')
reason+=['','모두 AMES/hERG/DILI 원시 예측 <0.5이고, 서로 다른 scaffold이다. 이 표시는 실제 안전성을 뜻하지 않는다. Morgan radius2/2048bit/chirality Tanimoto 최대 후보 간 유사도는 '+f'{final.max_similarity_selected.max():.3f}.','', '검토 제외 사례: C3B0914는 기본 29위이나 HIA 예측 0.000565; C3B0114는 기본 61위이나 HIA 0.3359. C3B0001은 Affinity −7.066, C3B0229는 −7.643으로 선택된 후보 대비 약한 값이다. 이 기준은 사후 가중치 변경이 아니라 상세 검토상의 한계 판단이다.','', 'PARPi 점수는 C-1 동점 때문에 순위에 사용하지 않았다. Chemprop 전체 추론도 없어서 사용하지 않았다. 대조군은 별도 계산했으며 후보 순위 모집단에 포함하지 않았다.']
(O/'selection_rationale.md').write_text('\n'.join(reason)+'\n',encoding='utf8')
report=['# Phase D-1 분석 요약','',f'- 검증된 C-3 성공 1,159개를 재사용했다. 결측·중복·비유한 핵심값 제외 0개. CNNscore ≥0.5는 {int(d.pose_priority.sum())}개, strict predicted risk는 {int(d.strict_low_predicted_risk.sum())}개. 최종 6개는 모두 두 조건을 만족한다.','- 기본/활성 중심/독성 고려 가중치는 결과 전 고정했다. 세 독성 원시값 모두 <0.3/<0.5/<0.7인 개수는 risk_threshold_sensitivity.json에 기록했다. Pareto 비지배는 '+str(int(d.pareto_nondominated.sum()))+'개이며 단독 선정 근거가 아니다.','- GNINA top1은 CNNscore 기본 정렬 첫 pose이며 Affinity, CNNscore, CNNaffinity를 같은 pose에서 추출했다. CNNscore는 자세 품질 예측으로 실제 결합 확률이 아니다. 공식 설명: https://github.com/gnina/gnina','', '## 최종 후보','', '| ID | 그룹 | RF pIC50 | ESOL logS | HIA | AMES/hERG/DILI | Affinity | CNNscore | CNNaffinity | 기본 순위 |','|---|---|---:|---:|---:|---|---:|---:|---:|---:|']
for x in final.itertuples():report.append(f'| {x.candidate_id} | {x.group} | {x.rf_pic50:.3f} | {x.esol_mlp_log_mol_l:.3f} | {x.admet_HIA_Hou:.3f} | {x.admet_AMES:.3f}/{x.admet_hERG:.3f}/{x.admet_DILI:.3f} | {x.top1_affinity_kcal_mol:.3f} | {x.top1_CNNscore:.3f} | {x.top1_CNNaffinity:.3f} | {x.rank_base} |')
report+=['','## 기존 약물 및 구조','', '| 참고 약물 | Affinity | CNNscore | CNNaffinity | 근거 |','|---|---:|---:|---:|---|']
for k,x in ref.items():report.append(f"| {k} | {x['top1']['affinity_kcal_mol']:.3f} | {x['top1']['CNNscore']:.3f} | {x['top1']['CNNaffinity']:.3f} | {x['status']} |")
report+=['','Olaparib은 A-3의 동일 입력·설정 redock을 재사용했고 나머지 세 약물은 C-3와 동일 GNINA 설정으로 별도 도킹했다. Olaparib의 crystal pose 출발과 다른 참고 약물의 별도 준비 입력 차이는 대조군 비교 한계다. 약물 점수는 후보 순위에 반영하지 않았다.','',f'최종 6개의 scaffold는 모두 다르고 최대 후보 간 Tanimoto는 {final.max_similarity_selected.max():.3f}. 570개 학습/curated 데이터 정확 중복은 0개다. 참조 약물 및 학습 구조와의 최대 유사도는 final_candidates.csv에 있다. 상세 3개 접촉은 pose_contact_review.json에 실제 좌표로 기록했다. 세 top1 pose 모두 결정 Olaparib 위치 인근(중심거리 0.83–2.93 Å)에 있고 receptor heavy atom과 1.5 Å 미만 접촉은 없었다. 4 Å 이내 접촉은 각각 74/93/70쌍이며 수소결합으로 판정하지 않았다.','', '## 순위 민감도','', '기본 순위와 활성 중심/독성 고려 강화 순위의 Spearman ρ는 각각 0.973/0.955다. Top20 중복은 17/15, Top100 중복은 87/77개다. 최종 6개 중 C 후보는 활성 중심 순위가 237–380위로 낮아 선정이 가중치에 민감하다. 세 독성 원시값 모두 <0.3/<0.5/<0.7인 물질은 132/550/623개다.','', '## D-2 출발 구조 제안','', ', '.join(seeds.candidate_id)+'. 서로 다른 scaffold이며 출발 구조로만 제안한다. REINVENT4는 실행하지 않았다.','', '## 한계','', 'C-1 PARPi 최고점 동점 191,371개와 30,000개 사전 선별, C-3 실패 841개 및 실패군에만 있는 701 scaffold 때문에 최종 6개가 원래 라이브러리를 대표하지 않는다. B/C 도킹 성공률은 64.7/51.2%로 다르다. RF test RMSE 1.006, Chemprop 1.304이며 전체 Chemprop 추론은 없다. ADMET은 실제 독성이 아닌 예측값이고, 도킹은 단일 receptor·기본 seed 기반이다. 실험적 PARP1 저해 활성·안전성·치료 효과는 확인되지 않았다.','', '재현: `python scripts/run_d1_selection.py` 다음 `python scripts/finalize_d1.py`. 동일 입력 해시와 후보 순서를 별도 프로세스에서 검증한다.']
(O/'phase_d1_summary.md').write_text('\n'.join(report)+'\n',encoding='utf8')
print(json.dumps({'final_ids':final.candidate_id.tolist(),'review':len(review),'reference_docked':4,'pose_reviews':len(pose_rows),'final_sha256':v['final_sha256']}))
