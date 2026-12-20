# 확인된 참고문헌 및 남은 확인 사항

E-1 `experiment/e1/references_and_licenses.md`의 `needs_verification` 항목을 원 논문 페이지·PubMed·RCSB에서 대조했다. **이 문헌의 내용은 배경 근거이며 본 프로젝트의 후보 효능을 입증하지 않는다.** 최종 보고서에는 실제 인용한 항목만 통일된 형식으로 수록한다.

| 용도 | 확인된 서지 | 공식 근거 |
|---|---|---|
| BRCA–PARP 합성치사 | Bryant HE 외, “Specific killing of BRCA2-deficient tumours with inhibitors of poly(ADP-ribose) polymerase,” *Nature* 434, 913–917 (2005). DOI `10.1038/nature03443` | https://pubmed.ncbi.nlm.nih.gov/15829966/ |
| BRCA1/2–PARP 합성치사 | Farmer H 외, “Targeting the DNA repair defect in BRCA mutant cells as a therapeutic strategy,” *Nature* 434, 917–921 (2005). DOI `10.1038/nature03445` | https://www.nature.com/articles/nature03445 |
| BRCA 변이 난소암의 임상적 배경 | Moore K 외, “Maintenance Olaparib in Patients with Newly Diagnosed Advanced Ovarian Cancer,” *New England Journal of Medicine* 379, 2495–2505 (2018). DOI `10.1056/NEJMoa1810858` | https://pubmed.ncbi.nlm.nih.gov/30345884/ |
| 사용 구조 7KK4 | RCSB PDB, “Structure of the catalytic domain of PARP1 in complex with olaparib,” PDB DOI `10.2210/pdb7KK4/pdb`; 1.96 Å, 2021 공개. 해당 구조의 1차 논문: Ryan K 외, “Dissecting the molecular determinants of clinical PARP1 inhibitor selectivity for tankyrase1,” *Journal of Biological Chemistry* 296, 100251 (2021), DOI `10.1074/jbc.RA120.016573` | https://www.rcsb.org/structure/7KK4 |
| PARPi-Predict | Ai D 외, “A multi-task FP-GNN framework enables accurate prediction of selective PARP inhibitors,” *Frontiers in Pharmacology* 13 (2022). DOI `10.3389/fphar.2022.971369` | https://www.frontiersin.org/journals/pharmacology/articles/10.3389/fphar.2022.971369/full |
| Chemprop | Heid E 외, “Chemprop: A Machine Learning Package for Chemical Property Prediction,” *Journal of Chemical Information and Modeling* 64, 9–17 (2024). DOI `10.1021/acs.jcim.3c01250` | https://pubmed.ncbi.nlm.nih.gov/38147829/ |
| ESOL 데이터 배경 | Delaney JS, “ESOL: Estimating Aqueous Solubility Directly from Molecular Structure,” *Journal of Chemical Information and Computer Sciences* 44, 1000–1005 (2004). DOI `10.1021/ci034243x` | https://pubs.acs.org/doi/10.1021/ci034243x |
| ADMET-AI | Swanson K 외, “ADMET-AI: a machine learning ADMET platform for evaluation of large-scale chemical libraries,” *Bioinformatics* 40(7), btae416 (2024). DOI `10.1093/bioinformatics/btae416` | https://pubmed.ncbi.nlm.nih.gov/38913862/ |
| GNINA | McNutt AT 외, “GNINA 1.0: molecular docking with deep learning,” *Journal of Cheminformatics* 13, 43 (2021). DOI `10.1186/s13321-021-00522-2` | https://pubmed.ncbi.nlm.nih.gov/34108002/ |
| REINVENT4 | Loeffler HH 외, “Reinvent 4: Modern AI-driven generative molecule design,” *Journal of Cheminformatics* 16, 20 (2024). DOI `10.1186/s13321-024-00812-5` | https://link.springer.com/article/10.1186/s13321-024-00812-5 |
| ChEMBL 배경 | ChEMBL의 2023년 데이터베이스 논문 DOI `10.1093/nar/gkad1004`; **이 논문을 ChEMBL 37 데이터 릴리스의 고유 DOI라고 표기하지 않는다.** 버전별 데이터 DOI는 ChEMBL 공식 다운로드/인용 페이지에서 별도 확인 | https://chembl.github.io/citing-chembl-and-data-dois/ |

미확인: 학교/교수자의 표지 규정, 교수 제공 ChEMBL 37 ZIP의 재배포 허가와 버전별 DOI, PARPi-Predict 가중치와 REINVENT prior의 재배포 권한. 이 문헌 확인은 해당 모델의 설치 버전·체크포인트가 논문 실험과 동일하다는 보증도 아니다. E-1 ADMET provenance 경로 오류는 `skill/references/evidence_map.md`의 올바른 `experiment/a2/model_manifest.json`을 따른다.
