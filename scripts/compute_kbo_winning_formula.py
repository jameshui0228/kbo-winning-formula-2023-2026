#!/usr/bin/env python3
"""
Compute 40 Team-Seasons (2023-2026) KBO Winning Formula decompositions:
Domestic vs. Foreign/AQ WAR, 5-Pillar OLS regressions, Top-5 vs. 6th+ Batter Depth,
Domestic SP/RP IP share, and 1-Run Game YoY reproducibility.
"""
import json, os, pathlib
import numpy as np
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATIZ_DIR = pathlib.Path(os.environ.get("KBO_STATIZ_DIR", str(ROOT / "data_raw" / "statiz_tables")))
OUT_DATA = ROOT / "outputs" / "data"
OUT_DATA.mkdir(parents=True, exist_ok=True)

def ip_to_dec(s):
    s = pd.to_numeric(s, errors="coerce")
    w = np.floor(s)
    return w + np.round((s - w) * 10) / 3.0

exact_foreign_set = {
    "맥카티","맥키니","메디나","반즈","벤자민","뷰캐넌","브랜든","산체스","수아레즈","슐서","스트레일리","알칸타라","앤더슨",
    "엘리아스","와이드너","요키시","윌커슨","켈리","쿠에바스","태너","파노니","페냐","페디","플럿코","후라도","스미스","버치",
    "네일","더거","라우어","레예스","바리아","발라조빅","알드레드","에르난데스","엔스","와이스","카스타노","코너","크로우","하트","헤이수스",
    "가라비토","감보아","데이비슨","라일리","로건","로젠버그","메르세데스","벨라스케즈","올러","웰스","잭로그","치리노스","콜어빈","톨허스트","패트릭","폰세","화이트",
    "대니엘","로드리게스","버하겐","베니지아노","보쉴리","보스","비슬리","사우어","아빌라","오러클린","와일스","짐머맨","카라스코","케네디","쿠싱","클레빈저","테일러","페덱","해치",
    "시라카와","코엔 윈","미야지","스기모토","왕옌청","유토","이이무라","타카다","타케다","토다","카네무라","코다","쿄야마","다카하시",
    "구드럼","도슨","러셀","렉스","로하스","마틴","소크라테스","알포드","에레디아","오그레디","오스틴","윌리엄스","피렐라",
    "디아즈","라모스","레이예스","맥키넌","제러드","페라자","리베라토","맥브룸","스톤","스티븐슨","위즈덤","카디네스","케이브","푸이그","플로리얼",
    "데일","마드리스","브룩스","블레인","세베리노","아데를린","카메론","카스트로","히우라","힐리어드","카데나스"
}

psb = pd.read_csv(STATIZ_DIR / "player_season_basic.csv")
psb["IP_dec"] = ip_to_dec(psb["IP"])
psb = psb[psb["year"].isin([2023, 2024, 2025, 2026])].copy()
missed = psb[(~psb["p_name"].isin(exact_foreign_set)) & (psb["p_name"].str.len() >= 4) & (~psb["p_name"].str.startswith(("남궁","황보","선우","제갈")))]["p_name"].unique().tolist()
for m in missed:
    exact_foreign_set.add(m)
psb["is_foreign"] = psb["p_name"].isin(exact_foreign_set)

t_map = {1001:"삼성", 2002:"KIA", 3001:"롯데", 5002:"LG", 6002:"두산", 7002:"한화", 9002:"SSG", 10001:"키움", 11001:"NC", 12001:"KT"}
code_map = {1001:"SS", 2002:"HT", 3001:"LT", 5002:"LG", 6002:"OB", 7002:"HH", 9002:"SK", 10001:"WO", 11001:"NC", 12001:"KT"}

gs = pd.read_csv(STATIZ_DIR / "games_schedule.csv")
gs_reg = gs[(gs["year"].isin([2023, 2024, 2025, 2026])) & (gs["leagueType"] == 10100) & (gs["state"] == 3)].copy()
gs_reg = gs_reg.drop_duplicates(subset=["s_no"])
gs_reg["hs"] = pd.to_numeric(gs_reg["homeScore"], errors="coerce")
gs_reg["as"] = pd.to_numeric(gs_reg["awayScore"], errors="coerce")
gs_reg = gs_reg.dropna(subset=["hs", "as"])
print("Reg games by year:", gs_reg.groupby("year").size().to_dict())

one_run = {}
for y in [2023, 2024, 2025, 2026]:
    gy = gs_reg[gs_reg["year"]==y]
    for tc in t_map:
        sub_h = gy[gy["homeTeam"]==tc]
        sub_a = gy[gy["awayTeam"]==tc]
        w1 = int(((sub_h["hs"] - sub_h["as"]) == 1).sum() + ((sub_a["as"] - sub_a["hs"]) == 1).sum())
        l1 = int(((sub_h["as"] - sub_h["hs"]) == 1).sum() + ((sub_a["hs"] - sub_a["as"]) == 1).sum())
        one_run[(y, tc)] = (w1, l1, round(w1 / max(w1 + l1, 1), 3))

# Also get official DefWAR per team-year from player_season_fielding or player_season_deepen
psf = pd.read_csv(STATIZ_DIR / "player_season_fielding.csv")
print("psf cols:", [c for c in psf.columns if "war" in c.lower() or "t_code" in c.lower() or "year" in c.lower()])

rows = []
for y in [2023, 2024, 2025, 2026]:
    for tc, kor in t_map.items():
        pt = psb[(psb["year"]==y) & (psb["t_code"]==tc) & (psb["IP_dec"]>0)].copy()
        bt = psb[(psb["year"]==y) & (psb["t_code"]==tc) & (psb["PA"]>0) & (psb["IP_dec"].isna() | (psb["IP_dec"]==0))].copy()
        if len(pt) == 0:
            continue
        W = int(pt["W"].fillna(0).sum())
        L = int(pt["L"].fillna(0).sum())
        sp_mask = (pt["GS"].fillna(0) >= 5) | ((pt["GS"].fillna(0) > 0) & (pt["GS"].fillna(0) >= pt["G"].fillna(1) * 0.5))
        pt_sp = pt[sp_mask]
        pt_rp = pt[~sp_mask]

        dom_pt = pt[~pt["is_foreign"]]
        for_pt = pt[pt["is_foreign"]]
        dom_bt = bt[~bt["is_foreign"]].sort_values("WAR", ascending=False)
        for_bt = bt[bt["is_foreign"]]

        dom_sp = pt_sp[~pt_sp["is_foreign"]]
        dom_rp = pt_rp[~pt_rp["is_foreign"]]
        for_sp = pt_sp[pt_sp["is_foreign"]]
        for_rp = pt_rp[pt_rp["is_foreign"]]

        sp_era = float(pt_sp["ER"].sum() * 9.0 / max(pt_sp["IP_dec"].sum(), 1))
        rp_era = float(pt_rp["ER"].sum() * 9.0 / max(pt_rp["IP_dec"].sum(), 1))

        ab = bt["AB"].sum()
        obp = (bt["H"].sum() + bt["BB"].sum() + bt["HP"].fillna(0).sum()) / max(ab + bt["BB"].sum() + bt["HP"].fillna(0).sum() + bt["SF"].fillna(0).sum(), 1)
        slg = bt["TB"].sum() / max(ab, 1)

        dom_bat_top5 = float(dom_bt.head(5)["WAR"].sum())
        dom_bat_depth = float(dom_bt.iloc[5:]["WAR"].sum())
        dom_bat_all = float(dom_bt["WAR"].sum())
        dom_pit_all = float(dom_pt["WAR"].sum())
        for_pit_all = float(for_pt["WAR"].sum())
        for_bat_all = float(for_bt["WAR"].sum())

        dom_sp_ip_pct = float(dom_sp["IP_dec"].sum() / max(pt_sp["IP_dec"].sum(), 1) * 100)
        dom_rp_ip_pct = float(dom_rp["IP_dec"].sum() / max(pt_rp["IP_dec"].sum(), 1) * 100)

        top_for_p = for_pt.sort_values("WAR", ascending=False).head(2)[["p_name", "WAR"]].values.tolist()
        top_for_b = for_bt.sort_values("WAR", ascending=False).head(1)[["p_name", "WAR"]].values.tolist()
        top_dom = pd.concat([dom_pt[["p_name", "WAR"]], dom_bt[["p_name", "WAR"]]]).sort_values("WAR", ascending=False).head(3).values.tolist()
        w1, l1, wp1 = one_run[(y, tc)]

        rows.append({
            "year": y, "t_code": tc, "code": code_map[tc], "team": kor,
            "W": W, "L": L,
            "Domestic_WAR": round(dom_pit_all + dom_bat_all, 2),
            "Foreign_WAR": round(for_pit_all + for_bat_all, 2),
            "Total_WAR": round(dom_pit_all + dom_bat_all + for_pit_all + for_bat_all, 2),
            "Dom_Bat_WAR": round(dom_bat_all, 2),
            "Dom_Bat_Top5": round(dom_bat_top5, 2),
            "Dom_Bat_Depth": round(dom_bat_depth, 2),
            "Dom_Pit_WAR": round(dom_pit_all, 2),
            "Dom_SP_WAR": round(float(dom_sp["WAR"].sum()), 2),
            "Dom_RP_WAR": round(float(dom_rp["WAR"].sum()), 2),
            "For_Pit_WAR": round(for_pit_all, 2),
            "For_Bat_WAR": round(for_bat_all, 2),
            "SP_ERA": round(sp_era, 2),
            "RP_ERA": round(rp_era, 2),
            "OBP": round(float(obp), 4),
            "SLG": round(float(slg), 4),
            "Dom_SP_IP_pct": round(dom_sp_ip_pct, 1),
            "Dom_RP_IP_pct": round(dom_rp_ip_pct, 1),
            "one_run_W": w1, "one_run_L": l1, "one_run_wpct": wp1,
            "top_for_p": [(n, round(float(w), 2)) for n, w in top_for_p],
            "top_for_b": [(n, round(float(w), 2)) for n, w in top_for_b],
            "top_dom": [(n, round(float(w), 2)) for n, w in top_dom],
        })

df = pd.DataFrame(rows)
df["rank"] = df.groupby("year")["W"].rank(ascending=False, method="min").astype(int)
df["is_po"] = df.groupby("year")["W"].rank(ascending=False) <= 5

def ols_stats(X_cols, y_col="W"):
    X = df[X_cols].values
    y = df[y_col].values
    X_int = np.column_stack([np.ones(len(X)), X])
    beta, _, _, _ = np.linalg.lstsq(X_int, y, rcond=None)
    yhat = X_int @ beta
    r2 = 1 - np.sum((y - yhat)**2) / np.sum((y - y.mean())**2)
    Xz = (X - X.mean(axis=0)) / X.std(axis=0)
    yz = (y - y.mean()) / y.std()
    bz, _, _, _ = np.linalg.lstsq(Xz, yz, rcond=None)
    return {
        "r2": round(float(r2), 4),
        "intercept": round(float(beta[0]), 3),
        "slopes": {c: round(float(b), 3) for c, b in zip(X_cols, beta[1:])},
        "std_betas": {c: round(float(b), 3) for c, b in zip(X_cols, bz)},
    }

print("\n=== REGRESSIONS ===")
print("1. W ~ Domestic_WAR:", ols_stats(["Domestic_WAR"]))
print("2. W ~ Foreign_WAR:", ols_stats(["Foreign_WAR"]))
print("3. W ~ Domestic_WAR + Foreign_WAR:", ols_stats(["Domestic_WAR", "Foreign_WAR"]))
print("4. W ~ Dom_Bat + Dom_SP + Dom_RP + For_Pit + For_Bat:", ols_stats(["Dom_Bat_WAR", "Dom_SP_WAR", "Dom_RP_WAR", "For_Pit_WAR", "For_Bat_WAR"]))

print("\n=== SUB-COMPONENT CORRELATIONS & PLAYOFF GAPS ===")
po, npo = df[df["is_po"]], df[~df["is_po"]]
for col in ["Domestic_WAR", "Foreign_WAR", "Dom_Bat_WAR", "Dom_Bat_Top5", "Dom_Bat_Depth", "Dom_Pit_WAR", "Dom_SP_WAR", "Dom_RP_WAR", "For_Pit_WAR", "For_Bat_WAR", "SP_ERA", "RP_ERA"]:
    r, p = stats.pearsonr(df[col], df["W"])
    print(f"  {col:16s} | r={r:+.3f} (p={p:.4f}) | PO={po[col].mean():6.2f} vs NPO={npo[col].mean():6.2f} (gap={po[col].mean()-npo[col].mean():+.2f}) | SD={df[col].std():.2f}")

print("\n=== DOMESTIC IP SHARE IN SP vs RP (2023-2026) ===")
print(f"  4yr Avg Domestic SP IP%: {df['Dom_SP_IP_pct'].mean():.1f}% (2026: {df[df['year']==2026]['Dom_SP_IP_pct'].mean():.1f}%)")
print(f"  4yr Avg Domestic RP IP%: {df['Dom_RP_IP_pct'].mean():.1f}% (2026: {df[df['year']==2026]['Dom_RP_IP_pct'].mean():.1f}%)")

print("\n=== YEAR-BY-YEAR DOMESTIC vs FOREIGN SPREAD & CORR ===")
for y in [2023, 2024, 2025, 2026]:
    sub = df[df["year"]==y]
    rd, _ = stats.pearsonr(sub["Domestic_WAR"], sub["W"])
    rf, _ = stats.pearsonr(sub["Foreign_WAR"], sub["W"])
    spo, snpo = sub[sub["is_po"]], sub[~sub["is_po"]]
    print(f"  {y} | Dom r={rd:+.3f} SD={sub['Domestic_WAR'].std():.2f} (PO {spo['Domestic_WAR'].mean():.1f} vs NPO {snpo['Domestic_WAR'].mean():.1f}, gap +{spo['Domestic_WAR'].mean()-snpo['Domestic_WAR'].mean():.1f}) | For r={rf:+.3f} SD={sub['Foreign_WAR'].std():.2f} (PO {spo['Foreign_WAR'].mean():.1f} vs NPO {snpo['Foreign_WAR'].mean():.1f}, gap +{spo['Foreign_WAR'].mean()-snpo['Foreign_WAR'].mean():.1f})")

print("\n=== 1-RUN GAME YOY FLIP-FLOPS ===")
pairs = []
for tc, kor in t_map.items():
    for y in [2023, 2024, 2025]:
        r0 = df[(df["year"]==y)&(df["t_code"]==tc)].iloc[0]
        r1 = df[(df["year"]==y+1)&(df["t_code"]==tc)].iloc[0]
        pairs.append((kor, y, y+1, int(r0["one_run_W"]), int(r0["one_run_L"]), float(r0["one_run_wpct"]), int(r1["one_run_W"]), int(r1["one_run_L"]), float(r1["one_run_wpct"]), round(float(r1["one_run_wpct"]-r0["one_run_wpct"]), 3)))
pairs.sort(key=lambda x: abs(x[9]), reverse=True)
for p in pairs[:8]:
    print(f"  {p[0]:3s} {p[1]}->{p[2]}: {p[3]}-{p[4]} ({p[5]:.3f}) -> {p[6]}-{p[7]} ({p[8]:.3f}) | Δ={p[9]:+.3f}")

print("\n=== ALL 40 TEAM-SEASONS ===")
for y in [2023, 2024, 2025, 2026]:
    print(f"--- {y} ---")
    for _, r in df[df["year"]==y].sort_values("W", ascending=False).iterrows():
        po_tag = "PO " if r["is_po"] else "   "
        print(f"  {r['rank']:2d}위 {r['team']:3s} ({r['W']:2d}승) {po_tag} | Dom={r['Domestic_WAR']:5.1f} (Bat {r['Dom_Bat_WAR']:4.1f}[T5 {r['Dom_Bat_Top5']:4.1f}/Dep {r['Dom_Bat_Depth']:+4.1f}] SP {r['Dom_SP_WAR']:4.1f} RP {r['Dom_RP_WAR']:+4.1f}) | For={r['Foreign_WAR']:5.1f} (P {r['For_Pit_WAR']:4.1f} B {r['For_Bat_WAR']:4.1f}) | SP/RP {r['SP_ERA']:.2f}/{r['RP_ERA']:.2f} | ForTop: {r['top_for_p']} {r['top_for_b']}")

out = {
    "team_seasons": df.to_dict(orient="records"),
    "reg_dom": ols_stats(["Domestic_WAR"]),
    "reg_for": ols_stats(["Foreign_WAR"]),
    "reg_both": ols_stats(["Domestic_WAR", "Foreign_WAR"]),
    "reg_5way": ols_stats(["Dom_Bat_WAR", "Dom_SP_WAR", "Dom_RP_WAR", "For_Pit_WAR", "For_Bat_WAR"]),
    "one_run_flips": pairs[:10],
}
(OUT_DATA / "ku_sda_winning_formula_deep.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
print("\nSaved ku_sda_winning_formula_deep.json")
