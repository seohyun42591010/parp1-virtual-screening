# Phase C-2.1: 독성 예측 검토와 선별 방식 비교

## 입력 검증

C-2 full manifest는 30,000행, 938개 조각 완료 상태다. 결합 CSV의 SHA256이 완료 영수증과 일치하며, 938개 조각의 SHA256·행 수를 재검증했다. 115개 열에 결측이 없고 rank·parent SMILES 중복이 없다. 기존 primary/reserve 각 1,000개는 서로 중복되지 않으며 원본 예측값과 매핑이 일치한다. 기존 `risk_review_flag`의 1,963건과 1,768개 scaffold 그룹이 원시 AMES/hERG/DILI 열에서 재현됐다. A 방식으로 재선별한 후보의 순서도 기존 C-2 목록과 정확히 일치한다. 상세 영수증: `integrity.json`.

ADMET-AI 2.0.1의 설치된 `resources/data/admet.csv`는 AMES를 Mutagenicity, hERG를 hERG Blocking, DILI를 Drug Induced Liver Injury로 정의하고 모두 classification(0–1)으로 기록한다. [공식 endpoint 표](https://github.com/swansonk14/admet_ai/blob/main/admet_ai/resources/data/admet.csv)와 [공식 설명](https://admet.ai.greenstonebio.com/)은 분류 출력이 명명된 성질의 양성 확률임을 설명한다. 설치된 `admet_model.py`는 별도로 DrugBank 참조 percentile을 추가한다([공식 구현](https://github.com/swansonk14/admet_ai/blob/main/admet_ai/admet_model.py)). 본 분석은 `admet_AMES`, `admet_hERG`, `admet_DILI` **원시 예측 확률**을 사용했고 `_drugbank_approved_percentile` 열은 사용하지 않았다. 0.5, 0.3, 0.7, 0.9는 탐색적 기준이며 임상 안전성 판정 기준이 아니다.

## 분포

| 집단 | AMES 중앙값 / ≥0.5 | hERG 중앙값 / ≥0.5 | DILI 중앙값 / ≥0.5 | 하나 이상 ≥0.5 | 둘 이상 ≥0.5 | 셋 모두 ≥0.5 |
|---|---:|---:|---:|---:|---:|---:|
| 전체 30,000 | 0.335 / 27.5% | 0.749 / 75.6% | 0.857 / 75.2% | 27,787 | 21,085 | 4,606 |
| 기존 primary 1,000 | 0.280 / 20.6% | 0.804 / 83.4% | 0.868 / 84.3% | 983 | 741 | 159 |
| 기존 reserve 1,000 | 0.303 / 22.4% | 0.859 / 87.5% | 0.882 / 81.7% | 980 | 770 | 166 |

최소·최대·평균·사분위수는 `endpoint_distribution.csv`에, 집합별 중복 위험 수는 `endpoint_joint_counts.csv`에 있다. 전체 집단에서 세 항목 모두 0.5 미만은 2,213개(7.38%)다. 기존 후보에서 hERG와 DILI 예측 확률이 특히 높아, 하나 이상 0.5 이상인 비율이 98.15%가 된다.

기준을 0.3/0.5/0.7/0.9로 바꿀 때 전체 30,000개에서 하나 이상 기준 이상인 수는 각각 29,396 / 27,787 / 24,911 / 17,687개다. 기존 primary는 996 / 983 / 919 / 638개, reserve는 994 / 980 / 931 / 731개다. 자세한 두 항목 이상·세 항목 동시 집계는 `threshold_sensitivity.csv`에 있다.

전체 집단 Spearman 상관계수는 logP–hERG **+0.611**, ESOL logS–hERG **−0.597**, ADMET AqSolDB logS–DILI **−0.513**, HIA–hERG **+0.385**, 분자량–hERG **+0.333**, RF pIC50–hERG **+0.150**이다. ADMET의 물성 열은 설치된 패키지에서 RDKit으로 계산한 값이며, 상관관계는 모델 예측 간 관계다. 인과관계나 실측 독성 근거는 아니다. 전체 27개 상관계수는 `spearman_correlations.csv`에 있다.

## 선별 방식 비교

모든 백분위의 기준 모집단은 동일한 C-1 shortlist **30,000개**다. A는 RF/ESOL/HIA 백분위에 0.75/0.15/0.10을 적용했다. B는 0.60/0.12/0.08과, 세 독성 원시 확률을 30,000개 내에서 각각 순위화한 뒤 계산한 평균 역백분위에 0.20을 적용했다. C는 세 원시 독성 예측값이 모두 임계값 미만일 때만 A 순위로 선별했다. 세 방식 모두 80% 순위·20% 새 scaffold, scaffold당 최대 2개의 동일한 제한을 사용했다. 부족한 후보는 채우지 않았다.

| 방식 | 선택 수 | 검토 대상 ≥0.5 | RF pIC50 중앙값 | ESOL logS 중앙값 | HIA 중앙값 | scaffold | 기존 2,000개와 중복 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A 기존 | 2,000 | 1,963 (98.2%) | 7.033 | −4.537 | 0.9991 | 1,768 | 2,000 |
| B 위험 반영 | 2,000 | 1,877 (93.9%) | 7.007 | −4.369 | 0.9989 | 1,777 | 1,523 |
| C <0.3 | 433 | 0 | 6.652 | −2.911 | 0.3898 | 367 | 10 |
| C <0.5 | 1,582 | 0 | 6.642 | −3.543 | 0.7998 | 1,309 | 37 |
| C <0.7 | 2,000 | 1,197 (59.9%) | 6.736 | −3.864 | 0.9836 | 1,736 | 150 |

C <0.3의 적격 구조는 604개, C <0.5는 2,213개다. 구조당 최대 2개와 새 scaffold 할당 규칙을 적용하면 각각 433개 및 1,582개만 선택된다. C <0.5에서는 reserve가 582개뿐이다. C <0.7은 2,000개를 채우지만 0.5 기준 검토 대상이 여전히 1,197개다. 수용해도 AqSolDB 분포, 사분위수, 알려진 활성 구조·학습 자료 중복 수는 `selection_comparison.json`에 있다. A/B의 알려진 PARP1 활성 구조는 각각 3/2개, curated RF train 중복은 3/2개, 공식 upstream train 중복은 9/7개다. C 세 방식에서는 해당 중복이 확인되지 않았다. 이러한 중복은 선별 검토 정보이며 신규 활성의 독립 검증이 아니다.

**추천: B를 검토용 대안으로 유지한다.** A 대비 검토 대상이 86개 줄고, RF 중앙값은 0.026 낮으며 scaffold 수는 9개 많다. 다만 B도 1,877/2,000개가 탐색적 검토 플래그를 가지므로 독성 문제가 해소됐다고 볼 수 없다. C의 엄격한 필터는 후보 수·RF 예측·HIA의 감소가 크다. 기존 도킹 후보를 자동 교체하지 않았으며 최종 변경은 사용자 검토 후 결정한다. 각 방식 목록은 `experiment/activity/c2_1/`에, 추천 기록은 `recommended_strategy.json`에 저장했다.

## 기존 약물과 모델 사용 범위

기존에 별도로 평가한 Olaparib, Niraparib, Rucaparib, Talazoparib의 예측값을 `reference_comparison.csv`에 재사용했다. Olaparib과 Rucaparib은 RF 학습 구조와 일치한다. 네 약물의 AMES/hERG/DILI 원시 예측은 후보 범위 안팎에 다양하게 분포하므로 안전성의 절대 기준으로 삼지 않았다. 이 단계에서 새 추론은 수행하지 않았다.

| 기존 약물 | RF pIC50 예측 | AMES | hERG | DILI | RF train 중복 |
|---|---:|---:|---:|---:|---|
| Olaparib | 7.489 | 0.057 | 0.360 | 0.901 | 예 |
| Niraparib | 6.239 | 0.497 | 0.707 | 0.615 | 아니오 |
| Rucaparib | 7.379 | 0.652 | 0.782 | 0.809 | 예 |
| Talazoparib | 7.382 | 0.358 | 0.452 | 0.984 | 아니오 |

Chemprop은 B-1.1의 체크포인트 및 시험·스모크 추론 증거가 있으나 **C-2 전체 30,000개 비교 추론은 수행되지 않았다**. C-2 코드는 RF, ESOL, ADMET만 실행했고 Chemprop 출력 열·조각이 없다(`chemprop_audit.json`).

## 한계와 그림

분석 모집단은 C-1에서 이미 선택한 30,000개다. C-1 점수 1.0 동점이 191,371개이므로 전체 240만 화합물의 활동성 순위나 후보 전반을 대표하지 않는다. RF, ESOL, ADMET 예측은 각각 다른 학습 자료·목표를 사용하며, 이 가중치와 임계값은 탐색적 연구 설정이다. 예측 확률을 실제 독성·임상 안전성으로 해석하지 않는다. C-3 도킹은 시작하지 않았다.

그림은 `experiment/figures/c2_1/`의 `01_endpoint_distributions.png`, `02_all_vs_existing.png`, `03_strategy_review_rate.png`, `04_activity_toxicity_tradeoff.png`, `05_reference_comparison.png`, `06_scaffold_diversity.png`에 저장했다.
