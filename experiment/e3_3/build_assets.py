"""Local-only extraction. No model calls. Run from project root with existing saved outputs."""
import json,csv,hashlib,statistics as st,math
from collections import Counter,defaultdict
from pathlib import Path
from rdkit import Chem
from rdkit.Chem import Draw
from PIL import Image,ImageDraw,ImageFont
import matplotlib.pyplot as plt
O=Path('experiment/e3_3')
def put(f,v): (O/f).write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
hashes={}
def read(f):
 p='experiment/'+f
 hashes[p]=sha(p)
 return Path(p).read_text(encoding='utf-8-sig')
def j(f):return json.loads(read(f+'.json'))
def rows(f):return list(csv.DictReader(read(f+'.csv').splitlines()))
def num(x):return f'{float(x):.3f}'
def byid(rs):return {x['candidate_id']:x for x in rs}
a=defaultdict(list)
for line in read('activity/b1/eligible_activities.jsonl').splitlines():
 r=json.loads(line);assert r['standard_units']=='nM' and r['standard_relation']=='='
 a[r['parent_smiles']].append(9-math.log10(float(r['standard_value'])))
clean={k:st.median(v) for k,v in a.items() if max(v)-min(v)<=1}
cur=rows('activity/b1/parp1_curated')
assert len(a)==571 and sum(map(len,a.values()))==605 and len(cur)==len(clean)==570
assert all(abs(clean[r['smiles']]-float(r['pIC50']))<1e-8 for r in cur)
groups={s:{r['scaffold_group'] for r in cur if r['split']==s} for s in ['train','val','test']}
assert sum(map(len,groups.values()))==len(set.union(*groups.values()))==250
assert Counter(r['split'] for r in cur)==dict(train=476,val=47,test=47)
assert len(read('activity/b1/parp1_activity_raw.jsonl').splitlines())==2872
b=j('b1_1/validation')
rmse=[[num(v[s]['rmse']) for s in ['val','test']] for v in [*b['baseline'].values(),b['chemprop']]]
assert rmse==[['1.156','1.575'],['0.640','1.006'],['0.910','1.304']]
assert num(b['esol_mlp']['metrics']['test']['rmse'])=='0.707'
c=j('c1/validation')['full']['counts']
assert c['eligible_rows']-c['duplicate_eligible_rows']==c['eligible_unique']==c['scored_unique']==2404139
assert c['source_rows']-c['valid_rows']==121020
strat=j('c2_1/selection_comparison')['strategies']
assert [(x['n'],x['review_count'],x['unique_scaffolds'],num(x['metrics']['rf_pic50']['median'])) for x in (strat[0],strat[1],strat[3])]==[(2000,1963,1768,'7.033'),(2000,1877,1777,'7.007'),(1582,0,1309,'6.642')]
assert strat[3]['overlap_with_existing_count']==37
red=rows('docking/a3/redock_summary')
stats={k:[min(v),st.median(v),max(v)] for k in red[0] if k.startswith('top1') for v in [[float(x[k]) for x in red]]}
assert list(map(num,stats['top1_affinity_kcal_mol']))==['-13.440','-13.431','-13.414']
weights=json.loads(Path('configs/d1_selection.json').read_text())['weights']
assert all(abs(sum(w.values())-1)<1e-9 for w in weights.values())
dock=[sum(v for k,v in w.items() if k.startswith('top1'))*100 for w in weights.values()]
assert list(map(round,dock))==[35,40,30]
d1=byid(rows('d1/final_candidates')); d2=byid(rows('d2_1/candidate_comparison'))
summary=byid(rows('e1/candidate_summary'))
g='generation/d2/full/'
n=rows(g+'normalized'); d=rows(g+'docking'); sel=rows(g+'selection')
keys={r['structure_key'] for r in n if r['structure_key']}
eligible={r['structure_key'] for r in n if r['eligible']=='True'}
nov=set(j(g+'novelty')['isomeric_matches'])
qc=Counter({r['structure_key']:r['reject_reason'] for r in n if r['structure_key'] in keys-eligible}.values())
assert [len(n),len(keys),len(eligible),len(rows(g+'predictions')),len(keys&nov),len(eligible&nov),len(eligible-nov),len(sel),len(d)]==[3000,1009,1007,1007,11,10,997,150,150]
assert not nov.intersection(x['structure_key'] for x in sel)
fail=Counter(x['reason'] for x in d if x['status']!='success')
assert sorted(fail.values())==[2,10,30]
final=byid(rows(g+'final_candidates'))
assert set(final)==set(d2) and len(d2)==5 and len(d1)==6
for k,v in d2.items():
 assert v['candidate_smiles']==final[k]['structure_key']==summary[k]['smiles']
 assert v['seed_smiles']==d1[v['seed_id']]['parent_smiles']
 assert float(v['CNNscore_candidate'])>=.5 and max(float(v[t+'_candidate']) for t in ['AMES','hERG','DILI'])<.5 and max(float(v[t+'_delta']) for t in ['RF','ESOL'])>0
 for t,f in zip(['RF','ESOL','Affinity','CNNscore','CNNaffinity'],['rf_pic50','esol_mlp_log_mol_l','top1_affinity_kcal_mol','top1_CNNscore','top1_CNNaffinity']):
  assert abs(float(v[t+'_candidate'])-float(final[k][f]))<1e-6
  assert abs(float(v[t+'_seed'])-float(d1[v['seed_id']][f]))<1e-6
assert all(r['parent_smiles']==summary[k]['smiles'] for k,r in d1.items())
assert not set(clean).intersection(r['smiles'] for r in summary.values())
contacts=j('d1/pose_contact_review')['rows']
assert len(contacts)==3 and all(x['severe_clash_pairs_below_1_5A']==0 for x in contacts)
seeds=[]
for k in sorted({r['seed_id'] for r in n}):
 valid=[r['structure_key'] for r in n if r['seed_id']==k and r['structure_key']]
 u=len(set(valid)); v=len(valid)
 seeds.append([k,v,f'{v/10:.1f}%',u,f'{100*u/v:.1f}%',sum(x['seed_id']==k and x['status']=='success' for x in d),sum(r['seed_id']==k for r in d2.values())])
assert sum(r[3] for r in seeds)==1009 and sum(r[1] for r in seeds)==2361
print(qc,fail,seeds,stats)
tables={}
def table(key,section,title,columns,widths,data,sources):
 assert sum(widths)==160
 tables[key]=dict(section=section,topic=title,columns=columns.split(),mm=widths,rows=[list(map(str,r)) for r in data],sources=sources)
table('strategy','screen','전략별 선별과 예측 위험','전략 전체 플래그 비율 RF중앙값 골격',[23,23,26,28,33,27],[[label,x['n'],x['review_count'],f"{100*x['review_fraction']:.2f}%",num(x['metrics']['rf_pic50']['median']),x['unique_scaffolds']] for label,x in zip(['A','B','C<0.5'],[strat[0],strat[1],strat[3]])],['experiment/c2_1/selection_comparison.json'])
fr=rows('c3_1/failure_reasons')
assert sum(int(r['count']) for r in fr)==841
reasons={'unassigned_tetrahedral_stereo':'사면체 미지정','unassigned_double_bond_stereo':'이중결합 미지정','SDF_structure_mismatch':'SDF 불일치','ETKDG_embed_failed':'ETKDG 실패','output_validation_invalid_pose_sdf':'자세 SDF 검증'}
counts_by_reason={x['reason']:int(x['count']) for x in fr}
assert [counts_by_reason[k] for k in reasons]==[636,69,60,73,3]
table('failures','dock','미완료 841건의 단계와 원인','단계 원인 건수 비율',[42,67,22,29],[['출력 검증' if k.startswith('output_') else '준비',label,counts_by_reason[k],f"{100*counts_by_reason[k]/841:.2f}%"] for k,label in reasons.items()],['experiment/c3_1/failure_reasons.csv'])
table('weights','lead','가중치(%)','항목 기본 활성중심 위험강화',[46,36,39,39],[[label,*[f'{v:g}' for v in vals]] for label,vals in zip(['도킹','RF','독성 위험 감소','ESOL','HIA'],[dock]+[[100*w[k] for w in weights.values()] for k in ['rf_pic50','toxicity_favorable','esol_mlp_log_mol_l','admet_HIA_Hou']])],['configs/d1_selection.json'])
table('leads','lead','기존 후보 예측값','ID 순위 RF Affinity CNNscore CNNaffinity',[30,18,20,28,30,34],[[k,r['rank_base'],*[num(r[f]) for f in ['rf_pic50','top1_affinity_kcal_mol','top1_CNNscore','top1_CNNaffinity']]] for k,r in d1.items()],['experiment/d1/final_candidates.csv'])
table('risk','lead','후보의 용해도와 원시 ADMET 예측','ID logS HIA AMES hERG DILI',[32,28,25,25,25,25],[[k,*[num(r[f]) for f in ['esol_mlp_log_mol_l','admet_HIA_Hou','admet_AMES','admet_hERG','admet_DILI']]] for k,r in d1.items()],['experiment/d1/final_candidates.csv'])
table('seeds','expand','각 1000회 생성과 각 50개 선별','출발ID 유효 유효율 고유 고유율 성공 최종',[31,19,26,19,26,20,19],seeds,['experiment/e1/key_results.csv','experiment/d2_1/candidate_comparison.csv'])
table('generated','expand','생성 후보의 절대 예측값','ID 출발ID RF logS Affinity CNNs CNNa',[25,30,19,21,25,20,20],[[k,r['seed_id'],*[num(r[f+'_candidate']) for f in ['RF','ESOL','Affinity','CNNscore','CNNaffinity']]] for k,r in d2.items()],['experiment/d2_1/candidate_comparison.csv'])

tables['seeds']['sources'].append('experiment/e3_3/source_checks.json')
figs={}
def fig(key,sec,path,src,role,required=False):
 figs[key]=dict(section=sec,file=path,sources=src,role=role,required=required,width_mm=160,pixels=Image.open(path).size,sha256=sha(path))
for name,section,rs in [('D1','lead',d1),('D2','expand',d2)]:
 ids=list(rs)
 mols=[Chem.MolFromSmiles(summary[k]['smiles']) for k in ids]
 opt=Draw.MolDrawOptions();opt.legendFontSize=42;opt.minFontSize=29;opt.maxFontSize=41;opt.bondLineWidth=3
 pic=Draw.MolsToGridImage(mols,molsPerRow=3,subImgSize=(720,475),legends=ids,drawOptions=opt)
 path=(O/(name+'.png')).as_posix();pic.save(path,dpi=(330,330))
 fig(name,section,path,['experiment/e1/candidate_summary.csv',tables['leads' if name=='D1' else 'generated']['sources'][0]],'최종 후보 2D 구조와 ID',True)
 figs[name]['ids']=ids
for name,sec,file,src,role in [('RMSE','models','b1_pic50_model_comparison','experiment/b1_1/validation.json','동일 pIC50 과제 검증·시험 RMSE'),('delta','expand','d2_seed_changes','experiment/d2_1/candidate_comparison.csv','후보−출발 분자의 RF, ESOL, Affinity 세 패널')]:
 fig(name,sec,'experiment/figures/e3_1/'+file+'.png',[src],role)
flow=Image.new('RGB',(2000,830),'white');draw=ImageDraw.Draw(flow)
font=ImageFont.truetype('malgun.ttf',42);bold=ImageFont.truetype('malgunbd.ttf',47)
for i,labels in enumerate([['입력 행','전처리 행','적격 고유','활성 선별','도킹 대상','도킹 성공','기존 후보'],['생성 시도','유효 출력','고유 구조','적격·예측','비중복 적격','도킹 대상','도킹 성공']]):
 y=110+380*i
 draw.text((15,y-94),['ChEMBL 37  /  Lipinski 기준 적용 후 중복 제거','기존 후보 중 출발 분자 3종  /  Mol2Mol 생성 → 최종 후보 5개'][i],font=bold,fill='#143752')
 counts=[[c['source_rows'],c['valid_rows'],c['eligible_unique'],c['shortlist_rows'],2000,1159,len(d1)],[len(n),2361,len(keys),len(eligible),len(eligible-nov),len(sel),len(d)-sum(fail.values())]][i]
 for z,(label,count) in enumerate(zip(labels,counts)):
  x=142+285*z
  draw.rounded_rectangle((x-136,y,x+136,y+195),16,fill=['#E4F0F7','#DDF2EC'][i])
  draw.text((x,y+52),label,font=font,fill='#193548',anchor='mm')
  draw.text((x,y+132),f'{count:,}',font=bold,anchor='mm',fill='#103448')
 draw.text((15,y+214),['활성 선별 25,000 + 골격 보완 5,000  →  두 전략에서 각 1,000개 선정','도킹 대상 150개 중 구조 준비에서 42개 제외  →  성공 108개 중 5개 선정'][i],font=font,fill='#253950')
flow.save(O/'flow.png')
fig('flow','screen',str((O/'flow.png').as_posix()),['experiment/e1/key_results.csv','experiment/c1/validation.json'],'두 선별 경로와 분모')
# Direct projection of stored coordinates, no alignment or energy calculation.
paths=['data/reference/7kk4/olaparib_crystal_A.sdf','experiment/docking/a3/redock_seed42.sdf','experiment/docking/c3/full/poses/C3B0014.sdf']
assert sha(paths[-1])==contacts[0]['top1_sdf_sha256']
canvas,axs=plt.subplots(1,2,figsize=(7.2,2.85),layout='constrained',sharex=True,sharey=True)
for i,ax in enumerate(axs):
 for idx,color,line in [(0,'#626B77','--'),(i+1,'#006E83','-')]:
  m=Chem.SDMolSupplier(paths[idx])[0]; pos=m.GetConformer().GetPositions()
  for bond in m.GetBonds():
   ax.plot(*pos[[bond.GetBeginAtomIdx(),bond.GetEndAtomIdx()],:2].T,color=color,ls=line,lw=1.6)
 ax.set_aspect('equal',adjustable='box'); ax.set_title(['Olaparib (42)','C3B0014'][i],fontsize=11)
 ax.set_xlabel('x (Å)')
axs[0].set_ylabel('y (Å)')
canvas.savefig(O/'pose.png',dpi=300)
fig('pose','dock',(O/'pose.png').as_posix(),['experiment/docking/a3/redock_summary.csv','experiment/d1/pose_contact_review.json'],'7KK4 결정 09L 점선 대비 seed 42 및 C3B0014 top1 실선. 원좌표 xy 투영')
for p in paths+['configs/d1_selection.json','configs/c1_screening.json','scripts/curate_parp1_b1.py','scripts/d2_pipeline.py','scripts/finalize_d1.py','scripts/analyze_c2_1.py','scripts/c1_pipeline.py','scripts/prepare_a3.py','experiment/e3_3/build_assets.py']:
 hashes[p]=sha(p)
put('source_checks.json',dict(groups={k:len(v) for k,v in groups.items()},rmse=rmse,redock=stats,qc_excluded_unique=qc,prep_failures=fail,seed_totals=seeds,original_matches=[len(keys&nov),len(eligible&nov)],candidate_overlap=0,source_sha256=hashes))
put('figure_table_manifest.json',dict(figures=figs,tables=tables))
put('table_sources.json',{s:sha(s) for t in tables.values() for s in t['sources']})
put('asset_provenance.json',dict(manifest_sha256=sha(O/'figure_table_manifest.json'),assets=[dict(id=k,file=v['file'],sha256=v['sha256'],sources={s:sha(s) for s in v['sources']},transform=v['role'],code='scripts/build_e3_1_assets.py' if k in ['RMSE','delta'] else 'experiment/e3_3/build_assets.py') for k,v in {**figs,'pose':dict(figs['pose'],sources=paths+figs['pose']['sources'])}.items()]))
