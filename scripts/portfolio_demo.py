#!/usr/bin/env python3
"""Offline verification demo for kbo-winning-formula-2023-2026 deliverables and stored data."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "magazine/KU_SDA_매거진_원고_KBO승리방정식.md",
    "magazine/KU_SDA_매거진_웹프리뷰.html",
    "magazine/hero_대표사진_16x9.jpg",
    "magazine/charts/fig1_domestic_vs_foreign_scatter.png",
    "magazine/charts/fig1_domestic_vs_foreign_scatter.svg",
    "magazine/charts/fig2_five_pillars_depth.png",
    "magazine/charts/fig2_five_pillars_depth.svg",
    "magazine/charts/fig3_bullpen_obp_mechanism.png",
    "magazine/charts/fig3_bullpen_obp_mechanism.svg",
    "magazine/charts/fig4_myth_busters_1run.png",
    "magazine/charts/fig4_myth_busters_1run.svg",
    "reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.md",
    "reports/KBO_2023_2026_프로야구_트렌드_마스터리포트.pdf",
    "outputs/data/kbo_40_team_seasons_winning_formula.csv",
    "outputs/data/ku_sda_winning_formula_deep.json",
    "outputs/data/kbo_stuff_location_pitching_plus_2023_2026.csv",
]


def main() -> None:
    print("=== KBO Winning Formula (2023–2026) — Artifact & Statistics Check ===")
    missing = [rel for rel in REQUIRED_FILES if not (ROOT / rel).exists()]
    if missing:
        raise SystemExit(f"Missing required files: {missing}")
    print(f"[OK] Verified all {len(REQUIRED_FILES)} magazine, report, chart, and data deliverables.\n")

    deep = json.loads((ROOT / "outputs/data/ku_sda_winning_formula_deep.json").read_text(encoding="utf-8"))
    print("Key OLS Regressions (40 Team-Seasons, 2023–2026):")
    print(f"  1. Wins ~ Domestic WAR only : R² = {deep['reg_dom']['r2']:.3f}")
    print(f"  2. Wins ~ Foreign/AQ WAR    : R² = {deep['reg_for']['r2']:.3f}")
    print(
        f"  3. Wins ~ Domestic + Foreign: R² = {deep['reg_both']['r2']:.3f} "
        f"(std β: Domestic={deep['reg_both']['std_betas']['Domestic_WAR']:.3f} vs "
        f"Foreign={deep['reg_both']['std_betas']['Foreign_WAR']:.3f})"
    )
    print(f"  4. 5-Pillar Decomposition   : R² = {deep['reg_5way']['r2']:.3f} | std β = {deep['reg_5way']['std_betas']}\n")

    csv_path = ROOT / "outputs/data/kbo_40_team_seasons_winning_formula.csv"
    with csv_path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    champions = [r for r in rows if r["rank"] == "1"]
    print(f"Loaded {len(rows)} team-seasons from {csv_path.name}. Regular-season #1 clubs:")
    for c in champions:
        print(
            f"  {c['year']} {c['team']} ({c['W']}W) | "
            f"Domestic WAR = {c['Domestic_WAR']} (RP {c['Dom_RP_WAR']}, Bat 6th+ Depth {c['Dom_Bat_Depth']}) | "
            f"Foreign/AQ WAR = {c['Foreign_WAR']}"
        )


if __name__ == "__main__":
    main()
