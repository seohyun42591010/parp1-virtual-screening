# E-1 수치·해석 정정표

원본 산출물은 수정하지 않았다. `scripts/audit_e1_evidence.py`와 `scripts/build_e1_assets.py`로 저장 CSV/JSON을 경량 검산했다.

| 기존/혼동 표현 | 검산 결과와 원인 | 보고서 표현·영향 | 근거 |
|---|---|---|---|
| D20024 도킹 지표 개선 | seed 대비 Affinity −12.09956 → −11.27071 kcal/mol, 즉 +0.82885로 악화. CNNscore +0.02456, CNNaffinity +0.12536은 개선 | 도킹 점수 간 방향이 갈린다. “도킹 전반 개선” 금지 | `experiment/d2_1/candidate_comparison.csv` |
| D-2 5개 개선 | RF 5/5, ESOL 4/5, CNNscore 4/5, CNNaffinity 1/5 개선. Affinity 5/5 악화 | 모델별 trade-off로 표시. RF +0.1072~+0.3683은 예측 변화 | 같은 파일 |
| seed별 최종 후보의 순서 혼동 | C3B0014: D20007 1개; C3B0751: D20001/2/3 3개; C3C0251: D20024 1개 | 생성 시간·표 열 위치가 아니라 `seed_id` 사용 | `experiment/generation/d2/full/final_candidates.csv`, `experiment/d2_1/candidate_comparison.csv` |
| 300+356+353=1009인데 seed 간 중복 가능성 각주 | `normalized.csv`의 `structure_key`별 seed 집합의 교집합 0. 300/356/353은 seed별 유효 이성질체 parent 고유 키. 전역 1009와 동일 | seed 간 유효 구조 중복 0이라고 기술 | `experiment/generation/d2/full/normalized.csv`, `scripts/d2_pipeline.py` 135–171행 |
| 적격 1007과 원본 일치 11에서 996/997 혼동 | 적격 seed별 고유 300+355+352=1007, 전역 1007. 원본 일치 11 **고유 키 중 1개는 C3B0751 seed 자체라 적격에서 제외**, 적격과 교집합은 10키. 적격 1007개의 행은 2349개이고 그중 원본 일치 행은 88개 | 적격 원본 비중복 구조는 997키. 다만 예측 1007키에는 원본 일치 10키가 포함. 이는 원본 대조가 예측 후 선별에서 적용됐기 때문 | `normalized.csv`, `novelty.json`, `predictions.csv`, `scripts/d2_pipeline.py` 266–276행 |
| 원본 일치 11개의 범위 | 이성질체/연결성 일치 키가 각각 11개. 검사 대상은 전체 유효 1009키와 C-1 원본의 **전처리 성공 parent** 2,776,799행 | 전체 2,897,819행을 순회했지만 121,020행은 parent 대조 불가. coverage 100%는 행 순회율이며 구조 대조 성공률이 아님 | `novelty.json`, `experiment/c1/validation.json`, `scripts/d2_pipeline.py` 173–211행 |
| 신규성 주장 | 선택 150·도킹 150·최종 5개에서 C-1 원본 일치 0. 최종 5개는 curated 570/D-1 6과도 QC에서 제외 | “이 비교 범위에서 중복 없음”만 가능. 특허/세계 최초/REINVENT 사전학습 비포함은 미확인 | `selection.csv`, `docking.csv`, `final_candidates.csv`, `qc.json` |
| D-2 단계 수 | 3000 시도 → 2361 유효 행 → 1009 유효 고유 → 1007 적격 고유 → 1007 예측 → 150 선택·도킹 → 108 성공 → 5 최종 | 시도·행·고유 키·도킹 건을 같은 분모로 취급 금지 | `summary.json`, 각 stage receipt 및 CSV |
| D-2 실패 42 | 미지정 사면체 30, ETKDG 10, 미지정 이중결합 2 | GNINA 점수 악화로 인한 탈락이라고 쓰지 않음 | `docking.csv` |
| RMSE 대비 후보 변화 | RF test RMSE 1.0058 pIC50, ESOL test RMSE 0.7068 log mol/L. D-2 RF 개선 +0.107~+0.368은 RMSE보다 작다. ESOL 4개 개선은 +0.570~+0.842, D20024는 −0.348 | 작은 변화는 모델 오차 규모와 함께 신중히 해석. RMSE를 후보별 신뢰구간·유의성 검정으로 쓰지 않음 | `experiment/b1_1/validation.json`, `candidate_comparison.csv` |
| D-1 상위 100위만 최종 선정 | C 후보 3개의 기본 순위 130/156/224. B/C 균형, 포즈·위험 플래그, 상세 검토를 거친 별도 선택 | 6개는 전체 순위 1~6위가 아님. C 포함은 그룹 비교와 다양성 목적. 사후 선택의 한계 공개 | `experiment/d1/selection_rationale.md`, `final_candidates.csv` |
| C-3 기존 약물 비교 불가능 | C-3.1 시점에는 Olaparib만 A-3 재사용이었으나 D-1에서 나머지 3종을 같은 receptor/pocket/settings로 별도 도킹 | **최종 보고서에는 4종 점수 모두 존재**하되 Olaparib은 crystal redock 입력이라 직접 동등 비교 주의 | `experiment/d1/reference_docking_validation.json`, `experiment/c3_1/phase_c3_1_summary.md` |

남은 해석 제한: PARPi-Predict 공식 checkpoint의 완전한 훈련 독립성, ChEMBL 원본 전처리 실패 121,020행과의 구조 동일성, 특허 신규성, 실제 효능·독성은 확인되지 않았다. 이 제한은 결론의 범위를 제약하며 E-2에서 표현을 유지해야 한다.
