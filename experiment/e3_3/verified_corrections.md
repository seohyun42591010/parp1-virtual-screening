# 원본 재검산 및 해석 경계

근거 순위는 `skill/SKILL.md`에 따른다. 검산·해시는 `source_checks.json`, `table_sources.json`, `asset_provenance.json` 참조. 결과 경로는 기본 `experiment/` 기준이다. ChEMBL IC50는 기존 실측, 수·순위·RMSD는 계산, 모델 출력은 예측이다. 신규 효능·독성 실측이나 합성 검증은 수행하지 않았다.

## models · 측정과 예측

- `scripts/fetch_parp1_b1.py`, `scripts/curate_parp1_b1.py`, `b1/curation_metrics.json`, `activity/b1/`. ChEMBL 37 human PARP1 CHEMBL3105, 결합 assay B·직접 D·신뢰도 9, IC50 등호·nM. 단일 단백질 형식과 효소 설명, 세포·불명확 assay, 유효성 경고, 잠재 중복, 구조 결측·오류, 비양수·비유한 값 배제. RDKit FragmentParent와 Uncharger 적용 후 입체 SMILES로 묶음.
- 2,872 측정 → 605행 → 고유 parent **571종**. 행별 pIC50=9−log10(IC50[nM]). 같은 parent 안에서 pIC50 최대−최소 >1이면 측정 IC50 간 비가 10배 초과이므로 1종 제외(정확히 1은 허용). 절대 활성도 절단 없음. 남은 parent마다 pIC50 중앙값을 구해 570종. 적격 JSONL 재집계와 curated CSV 모든 값 대조. Murcko scaffold(무고리는 개별 parent 키) 기준 GroupShuffleSplit 두 차례, seed 42, 250그룹 중 200/25/25, 화합물 476/47/47, 교차 0. 실제 학습 476.
- `b1_1/validation.json`. 동일 pIC50 검증/시험 RMSE가 훈련 평균 1.156/1.575, Morgan RF 0.640/1.006, Chemprop D-MPNN 0.910/1.304. 관측 오차에 근거해 RF 채택. 단일 분할·시험 47개로 일반 우월성 불확실. ESOL MLP는 pIC50 오차와 우열 비교 불가한 별도 용해도 logS(log mol/L) 과제, 시험 67개 RMSE 0.707.
- PARPi-Predict 공식 시험 378행 중 공식 train과 구조가 같은 3행(`b1/validation.json` leakage) 제거, 조정 375행. ROC-AUC 0.7717, AP 0.9309 대 무작위 기준 양성률 309/375=0.824. 민감도 0.9644, 특이도 0.3333, 균형 정확도 0.6489(TP 298, FN 11, TN 22, FP 44). 음성 오분류와 양성 편중을 함께 고려. AP와 사다리꼴 PR 면적을 구분하고 ROC와의 차이에 인과를 부여하지 않는다. 분류 점수의 확률 보정·사전학습 독립성 미확인, IC50 환산 불가.
- `a2/model_manifest.json`의 models.admet_ai.output_semantics 및 `c2/admet_endpoint_metadata.csv`. ADMET-AI 52개 속성 + 52개 DrugBank 백분위. 원시 Ames 변이원성, hERG 채널 저해, 약물 유발 간손상(DILI), 사람 장 흡수(HIA) 예측만 선별에 사용하며 대사 등 미사용 속성을 평가에 포함하지 않는다. HIA는 흡수 지표이며 독성 3종에서 제외한다.

## screen · 분모와 순위

- `scripts/c1_pipeline.py`의 Lipinski 판정 뒤 적격 parent INSERT OR IGNORE, `configs/c1_screening.json`, `c1/validation.json`. ChEMBL 37 실제 파일 2,897,819행(과제 자료 2,921,148과 차이 원인 미확인) 중 성공 2,776,799행. Lipinski의 Rule of Five에서 MW≤500 Da, LogP≤5, HBD≤5, HBA≤10 중 위반 최대 1개. 통과 2,404,274행에서 중복 135행 제외 → 적격 고유 2,404,139개 모두 PARPi 추론. 점수 내림차순, 동점 parent SMILES 오름차순. 전체 추론 2,404,139개 중 1.0 동점 191,371개 간 활성 우열 미입증. 상위 25,000개를 제외한 나머지에서 골격별 최고점 1개씩을 다시 정렬해 5,000개 보완. 상위군에 이미 있는 골격도 가능하다. 합계 30,000개 중 18,486 scaffold.
- `scripts/analyze_c2_1.py` 및 `c2_1/selection_comparison.json`. P(x)는 30,000개 전체에서 오름차순 순위(1부터, 동점 평균)/30,000. 미만 개수로 대체하지 않음, 결측 검출 시 중단. 큰 값에 높은 P. 위험 플래그는 세 원시 위험 중 하나라도 ≥0.5.
  - A=.75P(RF)+.15P(ESOL)+.10P(HIA)
  - B=.60P(RF)+.12P(ESOL)+.08P(HIA)+.20T, T=mean(1−P(AMES),1−P(hERG),1−P(DILI)).
  - C는 세 원시 위험 모두 <0.5 조건 안에서 A 순위. 동점은 기존 rank, parent SMILES 순. 각 전략의 주 목록과 예비 목록을 차례로 최대 1,000개씩, 점수 80% 우선·신규 scaffold 20% 목표, 부족분 순위 보충, 합산 scaffold당 최대 2개.
- `strategy` 표 순 A/B/C. 총 2,000/2,000/1,582(1,000+582), 플래그 1,963/1,877/0(98.15/93.85/0%), RF 중앙값 7.033/7.007/6.642, 골격 1,768/1,777/1,309. B의 완만한 변화와 C의 활성·범위 감소를 비교. C의 0은 필터의 결과이며 실측 안전성 미확인. A∩C 37개, C 기준 37/1,582=2.34%, A 기준 37/2,000=1.85%.
- `c3/selection_manifest.json`. 실제 B 우선 1,000, C 순회에서 B 중복 66·합산 골격 제한 4건을 건너뛰어 1,000. 합계 2,000개 중 중복 0, 골격 1,719개, 최대 2개, 플래그 934/0. 비무작위여서 군 간 인과 추론 불가.

## dock · 좌표와 실패

- `scripts/prepare_a3.py`, `configs/a3_docking.json`, `docking/a3/docking_manifest.json` 및 `redock_summary.csv`. 7KK4(1.96 Å) A사슬 수용체, 물·이온 제거, 결손 잔기 복구 없음. 09L 결정 좌표로 autobox +4 Å와 RMSD 기준 설정. 입력은 별도 ETKDG seed 42 및 MMFF 처리 Olaparib. GNINA 1.3.3, exhaustiveness 8, 9 poses, CNN 재점수화. 동일 수용체 좌표계에서 재정렬 없이 대칭 고려 중원자 CalcRMS. 단일 구조·리간드 자세 회복에 한정.
- seed 42/43/44 top1 Affinity −13.431/−13.414/−13.440 kcal/mol, **−13.440~−13.414**, 중앙 −13.431. RMSD 1.0135–1.0263 Å(중앙 1.0246), CNNscore 0.94545–0.94817(0.94755), CNNaffinity 7.707–7.734(7.712). [GNINA 원논문](https://pmc.ncbi.nlm.nih.gov/articles/PMC8191141/)·[공식 설명](https://gnina.github.io/gnina/rsc_workshop2021/) 기준 Affinity는 경험적 도킹 점수(kcal/mol, 더 음수일수록 유리), CNNscore는 자세 품질 예측(0–1), CNNaffinity는 친화도 예측(pK). 두 CNN 출력은 클수록 유리하다. 실측 친화도·효능으로 환산하지 않는다.
- `benchmark/b2/dock_A/summary.json` 및 dock_B, `configs/c3_docking.json`. 물리 GPU 1개에서 리간드 8개 비교, 1→2 worker, 양쪽 8/8 성공, 45.313→29.579초(34.7% 단축). 본 선별 2 worker 각 CPU 8 threads. 전체 소요시간 외삽 없이 한 문단 이내.
- `c3_1/validation.json`, `failure_reasons.csv`, `original_stereo_lineage_summary.json`, `phase_c3_1_summary.md`. 화합물 단위 도킹 성공률 B 647/1,000=64.7%, C 512/1,000=51.2%. 총 1,159/2,000 성공. 미완료 841 중 실행 전 RDKit 준비·검증 838(사면체 636, 이중결합 69, SDF 불일치 60, ETKDG 73), 실행 후 pose SDF 검증 3, GNINA 프로세스 오류 0. 미완료 기준 75.62/8.20/7.13/8.68/0.36%. 미지정 합 705에서 원본부터 미지정 703(636+67), 정규화 후 새로 잠재적 이중결합 입체가 식별된 2건. SDF 추가 입체 태그는 조사한 10건에 한정. ETKDG 재시도 10건 포함 복구 검토 28건 중 검증 복구 0, 전체 복구 불가능성 미입증. 별도 골격 집계는 성공군 고유 1,018개, 실패군 전용 701개. 성공군만 분석할 때 선택 편향에 유의. 별도 원인 분석 없이 특정 물성·저친화도에 귀속하지 않는다.

## lead · 다기준 의사결정

- `configs/d1_selection.json`, `scripts/run_d1_selection.py`, `scripts/finalize_d1.py`, `d1/validation.json`. 1,159개 완전 자료의 동일 top1에서 동점 평균 백분위. RF·CNNaffinity·CNNscore·ESOL·HIA 오름차순, Affinity와 위험 3종 내림차순 순위/1,159(위험은 세 역순위 평균). `weights` 표의 도킹/RF/위험/ESOL/HIA 순 기본 35/30/20/10/5%, 활성 40/40/10/7.5/2.5%, 위험 강화 30/25/30/10/5%, 각 합 100%. 도킹 내부 CNNaffinity/Affinity/CNNscore=4:2:1, 기본 20/10/5%p. 동점 CNNaffinity, RF 내림차순 후 ID 오름차순.
- `d1/rank_sensitivity.csv`. 기본 대비 활성/위험 강화 Spearman 0.973/0.955는 전체 순위 일치도. 상위 20개 중 17/15개, 100개 중 87/77개 유지. 검정이나 개별 안정성 보장으로 해석하지 않는다.
- CNNscore≥0.5 우선군 458개, 상세 검토 20개, 최종 세 위험 각각 <0.5와 B/C 각 3종 균형, 6개 골격. `d1/final_candidates.csv`의 selection_reason과 `selection_rationale.md`로 기본 순위 및 약점 확인. C3B0014(1) 모든 시나리오 4위 이내, C3B0019(50) RF 7.054·HIA 0.972는 상대적으로 높고 DILI 0.016은 낮으나 자세 점수 0.659는 낮음, C3B0751(76) 도킹 대비 RF·용해도 열세, C3C0238(130) CNNaffinity 대비 HIA 0.509, C3C0251(156) 자세·흡수 대비 활성 중심 295위, C3C0277(224) Affinity 대비 HIA 0.538·활성 중심 380위. Morgan 반경 2, 2,048비트, 입체 고려 최대 Tanimoto 0.250. 정제 570종과 정확 일치 0. HIA의 후보 간 차이를 임상적 경계값으로 단정하지 않는다.
- `d1/pose_contact_review.json`. C3B0014/C3C0251/C3C0277의 4 Å 이내 중원자 접촉 74/93/70쌍, 1.5 Å 미만 0쌍. 수소결합·실측 결합 증거로 확대하지 않는다. `pose`는 결정 09L 점선과 저장된 seed 42 및 C3B0014 첫 자세 실선의 xy 투영으로 깊이 정보가 없다.
- `d1/reference_docking_validation.json`, `reference_comparison.csv`. Olaparib은 A-3 재도킹 seed 42 저장 결과 재사용. Niraparib/Rucaparib/Talazoparib만 별도 도킹. RF 학습과 정확 일치한 Olaparib·Rucaparib의 독립 평가 한계 및 입력 차이를 명시. 순위 모집단 외부이며 임상 효능 비교 불가.

## expand · 생성과 재평가

- `configs/d2/run.json`, `scripts/d2_pipeline.py`, `generation/d2/full/`의 normalized·novelty·predictions·selection·docking·final_candidates, 경량 대체 `source_checks.json`과 `e1/key_results.csv`. REINVENT4 4.8.24 Mol2Mol CPU sampling, 온도 1.0, RL 미실시. 3종 각 1,000회 → 유효 2,361 → 고유 1,009(출발군 간 중복 0). QC로 출발 구조 일치 1종·Lipinski 위반 2개인 1종을 제외해 적격 1,007종. QC 직후 유효 고유 전체에서 ChEMBL 정규화 입체 SMILES 일치 검사(11/1,009, 적격 10/1,007, 연결성 키 별도 대조), 적격 **전부** 1,007개 재예측 후 선정 때 일치 10종 제외 → 997개. 정제 570종과 최종 5종의 정확 구조 일치 0은 별도 비교 결과.
- 원본 2,897,819행을 읽었으나 구조 대조 가능 2,776,799행, 전처리 제외 121,020행 대조 불가. 최종 5종은 이 비교 범위에서만 ChEMBL 비중복. 특허 신규성·세계 최초·prior 학습 배제 미입증.
- 보고용 Δ=생성 후보−출발 분자. 원시 위험 R=max(AMES,hERG,DILI). S=ΔRF+0.35ΔESOL+0.25ΔHIA+0.5(R출발−R후보). 엄격 위험 통과 우선, S·출발 유사도 내림차순 후 구조 키 오름차순, 구조 중복 배제, 출발별 골격당 하나, 각 최대 50. **도킹 대상으로 선정된 150개 중 108개 성공**, 42개는 GNINA 실행 전 3D 준비 제외(사면체 30, ETKDG 10, 이중결합 2), 실행 후 실패 0.
- `seeds` 표 순서 C3B0014/C3B0751/C3C0251. 유효율 98.3/98.8/39.0%, 유효 내 고유 비율 30.5/36.0/90.5%, 고유 개수 300/356/353. 낮은 유효율과 높은 조건부 고유 비율이 공존 가능. 골격 다양성·신규성을 별도 판단. 각 50개 중 성공 39/35/34, 최종 1/3/1.
- 최종 CNNscore≥0.5, AMES/hERG/DILI 각각 <0.5, RF 또는 ESOL 개선, S+0.2ΔCNNaffinity 내림차순 후 ID 오름차순 최대 5개. `d2_1/candidate_comparison.csv`의 *_candidate와 *_seed를 직접 비교. RF/ESOL/CNNscore/CNNaffinity 개선 5/4/4/1개, Affinity 5개 모두 악화. ΔAffinity>0 악화, <0 개선. CSV 역부호 열은 보고서에서 제외. 악화 최대 D20003 +1.857, 최소 D20007 +0.300 kcal/mol. D20024는 +0.829 악화, RF 증가 최대(+0.368)·유일한 ESOL 감소(−0.348). ESOL 증가 최대 D20001(+0.842). RF +0.107~+0.368은 시험 RMSE 1.006 이내 규모, ESOL 변화 −0.348~+0.842는 0.707과 비교. RMSE는 개별 신뢰구간·유의성 문턱이 아니다. 선택된 5종의 상충관계이며 전체 생성기 효과·임상 순위로 확장하지 않는다.

## 인용 대장과 적용 범위

- [Zdrazil B et al. The ChEMBL Database in 2023: a drug discovery platform spanning multiple bioactivity data types and time periods](https://pubmed.ncbi.nlm.nih.gov/37933841/). Nucleic Acids Research 52(D1), D1180–D1192 (2024), DOI 10.1093/nar/gkad1004. 데이터 출처는 [ChEMBL](https://www.ebi.ac.uk/chembl/) release 37 및 `b1_1/library_source_verification.json`으로 분리. 릴리스 고유 DOI는 이번 확인 범위에서 미확정.
- `e3_1/reference_recheck.md`와 `e2_1/verified_references.md`의 원문 링크로 실제 인용을 연결. Bryant·Farmer의 합성치사, Moore 등 SOLO1(백금요법 완전·부분 반응 BRCA1/2 변이 신규 진단 진행성 난소암 등에서 olaparib 유지요법, 일차 지표 PFS), Ai의 PARPi, Heid의 Chemprop, Delaney의 ESOL, Swanson의 ADMET-AI, McNutt의 GNINA, Loeffler의 REINVENT4, Lipinski, 7KK4. 논문의 도구와 로컬 버전·가중치 구분.
- [RDKit 공식 프로젝트](https://www.rdkit.org/), [Rogers & Hahn, Extended-Connectivity Fingerprints, 2010](https://doi.org/10.1021/ci100050t), [Breiman, Random Forests, 2001](https://doi.org/10.1023/A:1010933404324). 언급한 방법과 직접 연결하며 미확인 인용은 제외.
