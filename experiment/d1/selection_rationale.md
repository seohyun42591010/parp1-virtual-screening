# D-1 최종 선정 근거

고정한 순위 규칙: `configs/d1_selection.json`. 1,159개 중 유효 1,159개, CNNscore ≥0.5 우선군 458개, 전체 상위 100개, strict-risk 별도 검토 100개, 상세 검토 20개, 최종 6개.

| ID | 그룹 | 기본/활성/독성 순위 | 근거와 한계 |
|---|---|---|---|
| C3B0014 | B | 1/4/1 | Base #1 and all scenarios top 4; high CNNscore 0.938, HIA 0.972 and all three risk predictions <0.5. |
| C3B0019 | B | 50/146/7 | RF 7.054, HIA 0.972 and low predicted DILI 0.016; CNNscore 0.659 limits pose confidence. |
| C3B0751 | B | 76/181/20 | Affinity -10.012, CNNscore 0.803 and CNNaffinity 7.317; lower RF 6.893 and ESOL -3.928 than leading B candidate. |
| C3C0238 | C | 130/237/64 | C comparator with Affinity -11.157 and CNNaffinity 7.459; HIA 0.509 is borderline and scenario ranks are less stable. |
| C3C0251 | C | 156/295/71 | C comparator with Affinity -12.100, CNNscore 0.848 and HIA 0.989; RF 6.741 and activity-scenario rank 295 are weaker. |
| C3C0277 | C | 224/380/107 | C comparator with Affinity -12.546 and CNNscore 0.920; HIA 0.538 and activity-scenario rank 380 warrant caution. |

모두 AMES/hERG/DILI 원시 예측 <0.5이고, 서로 다른 scaffold이다. 이 표시는 실제 안전성을 뜻하지 않는다. Morgan radius2/2048bit/chirality Tanimoto 최대 후보 간 유사도는 0.250.

검토 제외 사례: C3B0914는 기본 29위이나 HIA 예측 0.000565; C3B0114는 기본 61위이나 HIA 0.3359. C3B0001은 Affinity −7.066, C3B0229는 −7.643으로 선택된 후보 대비 약한 값이다. 이 기준은 사후 가중치 변경이 아니라 상세 검토상의 한계 판단이다.

PARPi 점수는 C-1 동점 때문에 순위에 사용하지 않았다. Chemprop 전체 추론도 없어서 사용하지 않았다. 대조군은 별도 계산했으며 후보 순위 모집단에 포함하지 않았다.
