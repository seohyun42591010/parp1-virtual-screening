# 집필 전 정보 배분안

content_checklist와 같은 ID로 주장·근거 필드·주 표현·쪽수를 계획한다. 13쪽은 예시다. 연구 중심 제목, 자연스러운 흐름을 유지한다. 자산 ID는 figure_table_manifest.json 기준이다.

| plan ID | 쪽 | 결정해야 할 연구 질문 | 한 번만 자세히 제시할 자료 | 근거 위치 |
|---|---:|---|---|---|
| intro | 1 | 왜 BRCA1/2 관련 난소암과 PARP1인가 | 표지 규정이 없으면 첫 면 제목·초록 한 문단(한국어 600–800자 내외 권장)·서론. 초록은 목적·대표 결과·핵심 결론 중심, 후보 ID 목록·가중치 식·단계별 수치·참고약 점수 나열 제외 | e3_1/reference_recheck, e2_1/verified_references |
| models | 2 | 어떤 모델을 왜 택했는가 | 학습 주체별 과제·선택 근거 비교. 정제·분할→그림 1 RMSE(캡션도 pIC50만)→관측 시험 오차로 RF 채택·일반화 한계. GPU 부족으로 채택했다는 추정 금지. 분류·용해도 별도 | b1/curation_metrics, b1_1/validation, e1/model_inventory |
| screen | 1.5 | 다양성과 위험을 어떻게 조정했는가 | 그림 2 두 경로 분모, 본문 관문별 목적·P와 식. 표 1 B의 제한적 개선·C 필터의 활성/범위 상충, 교집합 분모와 실제 두 군 선별 구별 | c1/validation, c2_1/selection_comparison, c3/selection_manifest |
| dock | 2 | 구조 검증과 누락 편향은 | 재도킹 범위·pose, 표 2 건수·비율, 본문 838/3/0과 대표 원인·표본·공간 편향. 병렬 한 문단에 CPU/GPU 비교→선택 설정·선택적 도킹 범위 통합 | docking/a3/redock_summary, c3_1, benchmark |
| lead | 2 | 왜 이 여섯 구조인가 | 표 3 가중치, 본문 방향·도킹 내부비·민감도. 표 4·5와 그림 4로 각 선정 이유·약점 비교. 접촉 한계. 본문에 참고약별 Affinity/CNNscore/CNNaffinity 순 수치와 해석 압축 | d1/final_candidates, rank_sensitivity, reference_comparison, pose_contact_review |
| expand | 2.5 | 생성으로 무엇이 달라졌는가 | 표 6 출발별 유효율·조건부 고유율과 성공·선정 연결(고유 수≠골격 다양성·신규성). 표 7 절대값·그림 5 구조·6 변화량, 본문 CNN 두 지표와 핵심 상충·오차 규모 | d2_1/candidate_comparison, e3_3/source_checks |
| discussion | 1 | 연구 질문에 대한 결론과 검증 우선순위는 | 두 후보군의 예측 오차·선택 편향과 실측 과제 통합 | verified_corrections |
| sources | 1 | 어떤 자료로 재생성하는가 | 짧은 진입점, 실험 재실행과 구별, 인용한 문헌만 | skill/SKILL.md, e3_3/README, 문헌 대장 |

## 압축 검토

- 충분하면 12쪽 미만 허용. 14쪽 초과 시 필요성과 압축 대안 기록. 글꼴·여백·판독성 유지, 강제 나눔 금지.
- 한 문단 한 주장. 각 표·그림은 첫 인용·해석 옆에 두고 큰 공백은 관련 문단 이동으로 줄인다. 표 분할·그림 축소로 맞추지 않는다.
- 새 자산 없이 초록·결론의 핵심 외에는 전수 반복을 덜어낸다. 구조 설명은 SMILES·그림으로 확인한 특징만, 잔기 결합·합성 가능성·효능 추측 금지.
