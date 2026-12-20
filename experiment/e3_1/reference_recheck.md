# E-3.1 참고문헌 재점검

기존 `experiment/e1/references_and_licenses.md`와 `experiment/e2_1/verified_references.md`를 대조하고 핵심 1차 출처를 재확인했다. 최종 보고서에는 실제 인용한 문헌만 정식 서지 형식으로 넣는다. 논문과 로컬 설치 버전·가중치의 동일성은 별개다.

| 항목 | 재확인 결과 | 1차 출처 |
|---|---|---|
| SOLO1 | Moore K 외, *Maintenance Olaparib in Patients with Newly Diagnosed Advanced Ovarian Cancer*, 2018, DOI `10.1056/NEJMoa1810858`. 주요 평가변수는 **progression-free survival(PFS)**. BRCA1/2 변이의 신규 진단 진행성 난소암 등, 백금 기반 화학요법에 완전/부분 반응한 환자군이다 | https://pubmed.ncbi.nlm.nih.gov/30345884/ |
| PARPi-Predict | Ai D 외, *A multi-task FP-GNN framework enables accurate prediction of selective PARP inhibitors*, 2022, DOI `10.3389/fphar.2022.971369`; PARP-1/-2/-5A/-5B 과제 | https://pubmed.ncbi.nlm.nih.gov/36304149/ |
| PDB 7KK4 | RCSB, *Structure of the catalytic domain of PARP1 in complex with olaparib*, PDB DOI `10.2210/pdb7KK4/pdb`, 해상도 1.96 Å; Ryan K 외 연관 논문은 기존 검증 서지에 따름 | https://www.rcsb.org/structure/7KK4 |
| Chemprop | Heid E 외, *Chemprop: A Machine Learning Package for Chemical Property Prediction*, 2024, DOI `10.1021/acs.jcim.3c01250` | https://pubs.acs.org/doi/10.1021/acs.jcim.3c01250 |
| REINVENT4 | Loeffler HH 외, *Reinvent 4: Modern AI-driven generative molecule design*, 2024, DOI `10.1186/s13321-024-00812-5`; 본 연구는 프로그램의 RL 기능을 사용하지 않았음 | https://link.springer.com/article/10.1186/s13321-024-00812-5 |
| Lipinski 원 논문 | Lipinski CA 외, *Experimental and computational approaches to estimate solubility and permeability in drug discovery and development settings*, 1997, DOI `10.1016/S0169-409X(96)00423-1`. 본 연구의 정확한 필터 임계값과 위반 1개 허용은 **로컬 설정** `configs/c1_screening.json`을 따른다 | https://www.sciencedirect.com/science/article/pii/S0169409X96004231 |
| ChEMBL 배경 논문 | DOI `10.1093/nar/gkad1004`는 *The ChEMBL Database in 2023: a drug discovery platform spanning multiple bioactivity data types and time periods*에 대응한다. 이를 ChEMBL 37 릴리스 고유 DOI로 표기하지 않는다 | https://www.ebi.ac.uk/chembl/ |

기존 E-2.1 목록의 Bryant, Farmer, Delaney, ADMET-AI, GNINA 및 Ryan 서지는 기존 공식 링크 검증 기록을 유지한다. 학교 표지 양식과 원본 ZIP·외부 checkpoint/prior 재배포 권한은 확인되지 않았으므로 추측하지 않는다.
