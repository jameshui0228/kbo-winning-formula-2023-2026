# KBO Winning Formula (2023–2026): Domestic Depth vs. Foreign Recruits

**Empirical decomposition of 40 KBO team-seasons (2,866 regular-season games · 882,837 3D-tracked pitches), published as a flagship editorial feature for [KU-SDA Magazine](https://ku-sda.com).**

Completed in November 2026 ([Korea University Sports Data Analysis — KU-SDA](https://ku-sda.com)). Includes the publication-ready magazine article, standalone HTML web preview, 4 editorial Retina PNG/SVG charts, CC-licensed hero photography, the full 2023–2026 KBO macro trends master report (PDF/MD + 5 atlases), verified datasets, and reproducible Python scripts.

[Magazine Feature (KR)](magazine/KU_SDA_매거진_원고_KBO승리방정식.md) · [Web Preview (HTML)](magazine/KU_SDA_매거진_웹프리뷰.html) · [KBO 2023–2026 Master Report (PDF)](reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.pdf) · [40 Team-Seasons CSV](outputs/data/kbo_40_team_seasons_winning_formula.csv) · [한국어](README.ko.md)

![Jamsil Baseball Stadium Night Game](magazine/hero_대표사진_16x9.jpg)
*Jamsil Baseball Stadium, Seoul. Photo: Cyberdoomslayer / Wikimedia Commons (CC BY-SA 4.0)*

## At a Glance

| Finding | Verified Result (2023–2026 · 40 Team-Seasons) |
|---|---|
| **Domestic vs. Foreign/AQ WAR** | Domestic WAR alone explains **81.0%** of team win variance (`r = +0.900`, `R² = 0.810`) vs. **28.2%** (`r = +0.531`) for Foreign + Asia Quarter (AQ) WAR. In joint OLS (`R² = 0.832`), standardized influence is **5× larger** for domestic rosters (`β = 0.826` vs. `0.167`). |
| **100% Pennant Rule** | All 4 regular-season #1 clubs (`2023 LG`, `2024 KIA`, `2025 LG`, `2026 KT`) ranked **#1 in Domestic WAR**—even when rivals posted historic foreign peaks (`2025 Hanwha 18.1 Foreign WAR`, `2024 Lotte 15.3 #1` finished 7th, `2024 Kiwoom 13.5 #3` finished 10th). |
| **5-Pillar Decomposition (`R² = 0.853`)** | **Domestic Bullpen WAR** ranked #1 in standardized impact (`β = 0.473`, `r = +0.789`, Playoff `+6.18` vs. Non-Playoff `+1.72`), while **Foreign Pitcher WAR** ranked last (`r = +0.305`, `β = 0.068`). |
| **Stars vs. 6th+ Batter Depth** | Domestic batters ranked **6th and below** (`r = +0.715`, Playoff `+3.72` vs. Non-Playoff `+0.01`) correlated much more strongly with wins than each team's top-5 domestic regulars (`r = +0.470`). |
| **Why Bullpen Beats Rotation** | Foreign/AQ pitchers absorb **41.5%** of starter innings (**44.9%** in 2026), compressing starter ERA spread (`SD = 0.53`). Meanwhile **98.6%** of bullpen innings (**94.3%** in 2026) belong strictly to domestic arms (`RP ERA SD = 0.73`, `r = -0.640` vs. `SP ERA r = -0.451`). |
| **3 Baseball Myths Debunked** | ① **1-Run Game Win%**: YoY `r = -0.113` (`p = 0.55`) — pure noise (`Samsung .346 → .647`, `Hanwha .571 → .290`). ② **RISP Clutch Gap**: Batter YoY `r = -0.009`, Pitcher `+0.020`. ③ **SB% Paradox**: Team SB% correlates negatively with wins (`r = -0.420`). |

![Domestic WAR vs Foreign/AQ WAR Scatter](magazine/charts/fig1_domestic_vs_foreign_scatter.png)

## Quick Verification Demo

No API keys or third-party packages required. Verifies every deliverable and prints the exact OLS regressions and 40-team-season champion table from the stored datasets:

```bash
git clone https://github.com/jameshui0228/kbo-winning-formula-2023-2026.git
cd kbo-winning-formula-2023-2026
python3 scripts/portfolio_demo.py
```

## Editorial Charts (`magazine/charts/`)

All 4 charts are shipped in both **2.5× Retina PNG (`1420px` width)** and **editable vector SVG**:

| Figure | Preview & Files | Analytical Focus |
|---|---|---|
| **Fig 1** | [`fig1_domestic_vs_foreign_scatter.png`](magazine/charts/fig1_domestic_vs_foreign_scatter.png) · [`.svg`](magazine/charts/fig1_domestic_vs_foreign_scatter.svg) | Domestic WAR (`R² = 81.0%`) vs. Foreign/AQ WAR (`R² = 28.2%`) across 40 team-seasons with named counterexamples (`2024 Lotte`, `2024 Kiwoom`, `2025 Hanwha` vs. `2025 LG`) |
| **Fig 2** | [`fig2_five_pillars_depth.png`](magazine/charts/fig2_five_pillars_depth.png) · [`.svg`](magazine/charts/fig2_five_pillars_depth.svg) | 6-pillar correlation breakdown (`Domestic Bullpen r = +0.789`, `6th+ Batter Depth r = +0.715`) & year-by-year Playoff vs. Non-Playoff WAR gap through the 2026 AQ era |
| **Fig 3** | [`fig3_bullpen_obp_mechanism.png`](magazine/charts/fig3_bullpen_obp_mechanism.png) · [`.svg`](magazine/charts/fig3_bullpen_obp_mechanism.svg) | Starter (`58.5%`) vs. Bullpen (`98.6%`) domestic IP share & Top-10 win-driver ranking (`OBP +0.675`, `RP ERA -0.640`, `DefWAR +0.494`) |
| **Fig 4** | [`fig4_myth_busters_1run.png`](magazine/charts/fig4_myth_busters_1run.png) · [`.svg`](magazine/charts/fig4_myth_busters_1run.svg) | 1-run win% YoY slope reversals (`r = -0.113`) & Signal (`v50 +0.920`, `Location+ +0.722`) vs. Noise (`RISP Clutch -0.009`) repeatability |

![Five Pillars & Batter Depth](magazine/charts/fig2_five_pillars_depth.png)

## Repository Map

| Directory / File | Description |
|---|---|
| [`magazine/KU_SDA_매거진_원고_KBO승리방정식.md`](magazine/KU_SDA_매거진_원고_KBO승리방정식.md) | Complete long-form Korean editorial article + CMS headlines & SNS lead copy |
| [`magazine/KU_SDA_매거진_웹프리뷰.html`](magazine/KU_SDA_매거진_웹프리뷰.html) | Browser-ready magazine preview page (Pretendard webfont, responsive editorial typography) |
| [`magazine/hero_대표사진_16x9.jpg`](magazine/hero_대표사진_16x9.jpg) | Primary 16:9 hero photo (`hero_1` original + `hero_2`, `hero_3` CC alternatives included) |
| [`reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.pdf`](reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.pdf) · [`.md`](reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.md) | Full-scale 2023–2026 KBO macro trend master report (ABS, pitch physics, park factors, ML `Stuff+`/`Location+`, club DNA) |
| [`outputs/atlas_charts/`](outputs/atlas_charts/) | 5 multi-panel KBO 2023–2026 macro trend atlases (`kbo_atlas1`–`kbo_atlas5`) |
| [`outputs/data/`](outputs/data/) | Verified 40-team-season CSV, ML `Stuff+`/`Location+`/`Pitching+` CSV, and structured JSON results |
| [`scripts/`](scripts/) | `portfolio_demo.py`, `compute_kbo_winning_formula.py`, `make_ku_sda_charts.py`, `compute_pure_kbo_deep_trends.py`, `build_kbo_stuff_and_durability.py` |

## Data Sources, Methodology & Photo Attribution

- **Scope**: 2023–2026 KBO regular seasons (40 team-seasons, 2,866 completed regular-season games `leagueType=10100, state=3`, 882,837 3D-tracked pitches). Large raw pitch-by-pitch exports are excluded via `.gitignore`; all aggregated verification tables and reproducible pipeline scripts are committed.
- **Innings & Classification**: Baseball notation innings (`.1 = 1/3`, `.2 = 2/3`) converted to decimal innings; complete 2023–2026 Foreign & Asia Quarter (AQ) whitelist applied cleanly without overlap.
- **Hero Image Licenses (Wikimedia Commons)**:
  - `hero_대표사진_16x9.jpg` / `hero_1_잠실야간경기_원본.jpg`: Cyberdoomslayer / Wikimedia Commons (**CC BY-SA 4.0**)
  - `hero_2_잠실항공뷰_대안.jpg`: Arne Müseler / Wikimedia Commons (**CC BY-SA 3.0 de**)
  - `hero_3_잠실외관_대안.jpg`: Christophe95 / Wikimedia Commons (**CC BY-SA 4.0**)
