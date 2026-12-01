# 외국인이 아니라 토종 뎁스가 우승을 가른다: 40개 팀-시즌이 증명한 KBO 승리 방정식 (2023–2026)

**2023–2026 KBO 10개 구단 전수 데이터(40개 팀-시즌 · 2,866경기 · 882,837구 3D 트래킹)로 검증한 ‘외국인 농사’의 진실과 3대 야구 통념 해부 — [KU-SDA 매거진](https://ku-sda.com) 아티클 & 마스터 리포트 아카이브**

2026년 11월 제작 ([고려대학교 스포츠 데이터 분석 학회 KU-SDA](https://ku-sda.com)). `ku-sda.com` 발행용 매거진 원고(Markdown), 웹 프리뷰(HTML), 고해상도 에디토리얼 차트 4종(PNG/SVG), CC 라이선스 대표 사진 3종, 기반이 된 KBO 2023–2026 프로야구 트렌드 마스터 리포트(PDF/MD + 아틀라스 5종), 검증 데이터(CSV/JSON) 및 재현 스크립트를 모두 수록했습니다.

[매거진 완성 원고 (MD)](magazine/KU_SDA_매거진_원고_KBO승리방정식.md) · [웹 매거진 프리뷰 (HTML)](magazine/KU_SDA_매거진_웹프리뷰.html) · [KBO 트렌드 마스터 리포트 (PDF)](reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.pdf) · [40개 팀-시즌 데이터 (CSV)](outputs/data/kbo_40_team_seasons_winning_formula.csv) · [English](README.md)

![서울 잠실야구장 야간 경기 전경](magazine/hero_대표사진_16x9.jpg)
*서울 잠실야구장 야간 경기 전경. 사진: Cyberdoomslayer / Wikimedia Commons (CC BY-SA 4.0)*

## 핵심 요약 (At a Glance)

| 핵심 발견 | 2023–2026 KBO 40개 팀-시즌 검증 결과 |
|---|---|
| **토종 vs 외국인·AQ WAR 5배 격차** | 토종 선수단 WAR은 단독으로 팀 승수 분산의 **81.0%**(`r = +0.900`)를 설명한 반면, 외국인·아시아쿼터(AQ) WAR은 **28.2%**(`r = +0.531`)에 그쳤습니다. 다중회귀(`R² = 0.832`) 표준화 영향력은 **토종 `β = 0.826` 대 외국인 `0.167`로 약 5배 차이**입니다. |
| **4년 연속 우승 공식 100% 적중** | 2023 LG · 2024 KIA · 2025 LG · 2026 KT까지 4년 연속 정규시즌 1위는 예외 없이 **토종 WAR 1위 구단**이었습니다. 반대로 외국인 WAR 1위(15.3) `2024 롯데`는 7위, 3위(13.5) `2024 키움`은 10위, 4년 역대 최고(18.1) `2025 한화`는 2위에 머물렀습니다. |
| **5개 전력 축 분해 (`R² = 0.853`)** | 표준화 영향력 1위는 **토종 불펜 WAR**(`β = 0.473`, `r = +0.789`, 가을야구 `+6.18` vs 하위권 `+1.72`)이었고, 가장 주목받는 **외국인 투수 WAR**은 꼴찌(`r = +0.305`, `β = 0.068`)였습니다. |
| **주전 5명 vs 6번째 이후 야수 뎁스** | 토종 야수 주전 상위 5명(`r = +0.470`)보다 **6번째 이하 백업·하위 타선 전체의 합산 WAR**(`r = +0.715`, 가을야구 `+3.72` vs 하위권 `+0.01`)이 순위를 훨씬 강하게 갈랐습니다. |
| **선발보다 불펜이 순위를 가르는 이유** | 선발 이닝의 **41.5%(2026년 44.9%)**는 외국인·AQ가 상향 평준화하지만(`SP ERA SD = 0.53`), 불펜 이닝의 **98.6%(2026년 94.3%)**는 순수 토종 영역이라 편차가 크게 벌어집니다(`RP ERA SD = 0.73`, `r = -0.640`). |
| **데이터로 깬 3대 야구 통념** | ① **1점 차 승률**: 연도 간 재현성 `r = -0.113`(`삼성 .346→.647`, `한화 .571→.290`). ② **득점권 클러치 갭**: 타자 `r = -0.009` · 투수 `+0.020`(완전 노이즈). ③ **도루 성공률의 역설**: 팀 승수와 음의 상관(`r = -0.420`). |

![토종 WAR vs 외국인·아시아쿼터 WAR 정규시즌 승수 비교](magazine/charts/fig1_domestic_vs_foreign_scatter.png)

## 빠른 검증 데모

별도 API 키나 외부 패키지 없이 저장된 검증 데이터에서 다중회귀 수치·4년 연속 우승 구단 테이블·산출물 무결성을 즉시 확인할 수 있습니다.

```bash
git clone https://github.com/jameshui0228/kbo-winning-formula-2023-2026.git
cd kbo-winning-formula-2023-2026
python3 scripts/portfolio_demo.py
```

## 수록 차트 4종 (`magazine/charts/`)

모든 차트는 웹 삽입용 **고해상도 PNG (`1420px`)**와 편집 가능한 **벡터 SVG** 각 1세트씩 포함했습니다.

| 차트 | 파일 경로 | 핵심 내용 |
|---|---|---|
| **그림 1** | [`fig1_domestic_vs_foreign_scatter.png`](magazine/charts/fig1_domestic_vs_foreign_scatter.png) · [`.svg`](magazine/charts/fig1_domestic_vs_foreign_scatter.svg) | 토종 WAR(`R² = 81.0%`) vs 외국인·AQ WAR(`R² = 28.2%`) 40개 팀-시즌 산점도 & 주요 반례(`2024 롯데`, `2024 키움`, `2025 한화 vs LG`) |
| **그림 2** | [`fig2_five_pillars_depth.png`](magazine/charts/fig2_five_pillars_depth.png) · [`.svg`](magazine/charts/fig2_five_pillars_depth.svg) | 토종 불펜(`r = +0.789`) · 6번째 이후 야수 뎁스(`r = +0.715`) 6대 축 분해 & 2023–2026 연도별 상·하위 5팀 WAR 격차 |
| **그림 3** | [`fig3_bullpen_obp_mechanism.png`](magazine/charts/fig3_bullpen_obp_mechanism.png) · [`.svg`](magazine/charts/fig3_bullpen_obp_mechanism.svg) | 선발(`58.5%`) vs 불펜(`98.6%`) 토종 이닝 점유율 구조 & KBO 정규시즌 승수 10대 결정 요인 랭킹 |
| **그림 4** | [`fig4_myth_busters_1run.png`](magazine/charts/fig4_myth_busters_1run.png) · [`.svg`](magazine/charts/fig4_myth_busters_1run.svg) | 1점 차 승률 연도 간 급반전 슬로프(`YoY r = -0.113`) & Signal(`구속 +0.920`, `Location+ +0.722`) vs Noise(`클러치 -0.009`) 재현성 비교 |

![토종 불펜과 6번째 이후 야수 뎁스 세부 분해](magazine/charts/fig2_five_pillars_depth.png)

## 저장소 폴더 구성

| 폴더 / 파일 | 설명 |
|---|---|
| [`magazine/KU_SDA_매거진_원고_KBO승리방정식.md`](magazine/KU_SDA_매거진_원고_KBO승리방정식.md) | `ku-sda.com` CMS 복사·붙여넣기용 완성 원고 + 대안 제목 2종 + 카드뉴스/SNS 리드 문구 |
| [`magazine/KU_SDA_매거진_웹프리뷰.html`](magazine/KU_SDA_매거진_웹프리뷰.html) | 브라우저에서 바로 열어보는 웹 매거진 발행 프리뷰 (Pretendard 웹폰트 적용) |
| [`magazine/hero_대표사진_16x9.jpg`](magazine/hero_대표사진_16x9.jpg) | 1순위 메인 대표 사진 (`hero_1` 원본 및 `hero_2` 항공뷰 · `hero_3` 저녁 외관 CC 대안 2장 포함) |
| [`reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.pdf`](reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.pdf) · [`.md`](reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.md) | 본 기사의 토대가 된 KBO 2023–2026 거시 트렌드 종합 리포트 (규정·ABS·구장·ML `Stuff+`/`Location+`·10개 구단 DNA) |
| [`outputs/atlas_charts/`](outputs/atlas_charts/) | KBO 2023–2026 트렌드 아틀라스 차트 5종 (`kbo_atlas1`–`kbo_atlas5`) |
| [`outputs/data/`](outputs/data/) | 40개 팀-시즌 승리 방정식 CSV, 자체 ML `Stuff+/Location+/Pitching+` CSV 및 5종 검증 JSON |
| [`scripts/`](scripts/) | 검증 데모(`portfolio_demo.py`), 승리 방정식 산출(`compute_kbo_winning_formula.py`), 차트 렌더링(`make_ku_sda_charts.py`) 및 KBO 트렌드 파이프라인 |

## 대표 사진 출처 표기 (CC 라이선스)

- **1순위 메인 (`hero_대표사진_16x9.jpg` / `hero_1_잠실야간경기_원본.jpg`)**: 사진: Cyberdoomslayer / Wikimedia Commons (CC BY-SA 4.0)
- **대안 A (`hero_2_잠실항공뷰_대안.jpg`)**: 사진: Arne Müseler / Wikimedia Commons (CC BY-SA 3.0 de)
- **대안 B (`hero_3_잠실외관_대안.jpg`)**: 사진: Christophe95 / Wikimedia Commons (CC BY-SA 4.0)
