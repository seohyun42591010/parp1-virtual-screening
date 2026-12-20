# 출처·버전·재배포 검토 대장

이번 단계는 로컬 manifest와 저장된 공식 URL만 대조했다. 논문 제목·DOI가 저장 근거에 없으면 `needs_verification`으로 남긴다. 외부 라이선스나 논문 서지를 추측하지 않는다.

| 자료/모델 | 확인된 출처·버전 | 보고서에서 할 일 | 재배포 상태 |
|---|---|---|---|
| PDB 7KK4, 09L | RCSB `https://files.rcsb.org/download/7KK4.cif`, `https://files.rcsb.org/ligands/download/09L_ideal.sdf`; 파일 해시는 `data/reference/7kk4/source_manifest.json` | mmCIF `_refine.ls_d_res_high` 1.9600 Å 확인. 원 논문 서지 `needs_verification`; Chain A, 09L, 전처리 조건은 `experiment/docking/a3/structure_manifest.json`, `docking_manifest.json`, preparation metadata에서 인용 | RCSB 이용 조건 확인 후 원본 구조 공개 |
| ChEMBL 37 구조 목록 | 교수 제공 ZIP과 추출 TXT의 SHA256 일치 `experiment/b1_1/library_source_verification.json`; 2,897,819행 | ChEMBL 37 공식 서지/라이선스·과제 원문 제공 범위 `needs_verification` | 교수 제공 원본 ZIP/TXT는 공개 전 권리 확인 |
| PARPi-Predict FP-GNN | `https://github.com/idrugLab/PARPi-Predict`; commit `1eee8d880b0c8ed5d7f81199644aaa0c8e28a5a1`; checkpoint SHA256 `e76e6070...` (`experiment/a2_1/model_manifest.json`) | 원 논문 제목/DOI `needs_verification`; 네 과제 중 PARP1 출력 표기 | 검사한 저장소에서 LICENSE 미발견. checkpoint/코드 재배포 보류 |
| Morgan RF, Chemprop D-MPNN | 로컬 학습 체크포인트·데이터/split `experiment/b1_1/validation.json`, `experiment/b1_1/model_manifest.json`; Chemprop checkpoint SHA256 `6a7c36e8...` | Chemprop 원 논문·설치 버전 확인 후 기재; RF는 비딥러닝 | 로컬 학습 가중치 공개 여부는 학습 데이터·패키지 조건 검토 후 결정 |
| ESOL descriptor MLP | Delaney processed 1,128행; `https://raw.githubusercontent.com/deepchem/deepchem/master/datasets/delaney-processed.csv`; 로컬 checkpoint SHA256 `131b5820...` | Delaney ESOL 논문 제목/DOI `needs_verification` | 원본 데이터 재배포 조건 확인 |
| ADMET-AI | `https://github.com/swansonk14/admet_ai`, 2.0.1, MIT(package source); 52 property + 52 DrugBank percentile 출력 (`experiment/a2_1/model_manifest.json`) | 개별 endpoint의 의미는 `experiment/c2/admet_endpoint_metadata.csv` 사용. 원 논문 DOI `needs_verification` | 패키지 내 가중치·DrugBank 참조 데이터는 별도 검토 |
| GNINA | `https://github.com/gnina/gnina`, Docker image `sha256:9da3dc61...`, GNINA v1.3.3 master:6fe1ce2 (`experiment/docking/a3/docking_manifest.json`) | 원 논문 서지 `needs_verification`; CNNscore와 Affinity의 단위·방향 명시 | 이미지·바이너리 재배포 안 함. upstream 조건 확인 |
| REINVENT4 Mol2Mol prior | `https://github.com/MolecularAI/REINVENT4`, 4.8.24; prior commit `b441244`, SHA256 `a0f40a2f...` (`experiment/environment/d2/model_manifest.json`) | 원 논문 서지 `needs_verification`; CPU sampling, RL 아님 | upstream Apache-2.0, prior 가중치 재배포는 별도 확인 |
| BRCA1/2–PARP 합성치사·난소암 | 현재 로컬 근거는 연구 서술과 모델/구조 manifest 중심 | **원 저널 논문 및 임상 근거 제목/DOI를 E-2에서 검증 필요**. 확인 전 정확한 효과 크기·적응증 단정 금지 | 해당 없음 |

공개 전 추가 확인: `models/`의 외부 checkpoint, `experiment/environment/d2/*.prior`, 교수 제공 원본 ZIP/TXT, 원본 구조 파일, 개인 경로·시간·장치 정보가 포함된 로그. `experiment/e1/`에는 전체 원본 데이터나 체크포인트를 복제하지 않았다. GitHub push는 E-1 범위 밖이다.
