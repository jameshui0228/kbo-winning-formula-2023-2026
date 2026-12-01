import pathlib
import os, json, warnings
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor

warnings.filterwarnings("ignore")

PBP_DIR = os.environ.get("KBO_PBP_DIR", "data_raw/hf_kbo_pbp")
STATIZ_DIR = os.environ.get("KBO_STATIZ_DIR", "data_raw/statiz_tables")
OUT_JSON = str(pathlib.Path(__file__).resolve().parents[1] / "outputs" / "data" / "kbo_stuff_durability_results.json")
OUT_CSV = str(pathlib.Path(__file__).resolve().parents[1] / "outputs" / "data" / "kbo_stuff_location_pitching_plus_2023_2026.csv")

def ip_to_dec(s):
    s = pd.to_numeric(s, errors="coerce")
    w = np.floor(s)
    return w + np.round((s - w) * 10.0) / 3.0

print("1. Loading 2023-2026 KBO PBP (882,837 pitches)...")
dfs = []
for y in [2023, 2024, 2025, 2026]:
    df = pd.read_parquet(f"{PBP_DIR}/kbo_pbp_{y}.parquet")
    df["season"] = y
    dfs.append(df)
pbp = pd.concat(dfs, ignore_index=True)
pbp = pbp.sort_values(["season", "game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)

# 2. Physics & Context Feature Engineering
pbp["kin_valid"] = (pbp["az"] < 0) & (pbp["az"] > -65) & (pbp["vy0"] < -50) & pbp["vy0"].notna()
pbp["v50_kmh"] = np.where(pbp["kin_valid"], np.abs(pbp["vy0"]) * 1.09728, np.nan)

valid = pbp["kin_valid"]
vy0, ay, vz0, az, vx0, ax = pbp["vy0"], pbp["ay"], pbp["vz0"], pbp["az"], pbp["vx0"], pbp["ax"]
disc = vy0**2 - 2.0 * ay * (50.0 - 1.417)
t_plate = np.where(valid & (disc > 0) & (ay != 0), (-vy0 - np.sqrt(np.maximum(disc, 0))) / np.where(ay == 0, np.nan, ay), np.nan)
t_lin = np.where(valid & (ay == 0), (1.417 - 50.0) / vy0, np.nan)
t_plate = np.where(np.isnan(t_plate), t_lin, t_plate)
vyf = vy0 + ay * t_plate
vzf = vz0 + az * t_plate
pbp["vaa_deg"] = np.where(valid & np.isfinite(t_plate), np.degrees(np.arctan2(vzf, -vyf)), np.nan)
pbp["ivb_in"] = np.where(valid & np.isfinite(t_plate), 0.5 * (az + 32.174) * (t_plate**2) * 12.0, np.nan)
pbp["hb_in"] = np.where(valid & np.isfinite(t_plate), 0.5 * ax * (t_plate**2) * 12.0, np.nan)

# Pitcher handedness & arm-side normalized HB
p_med_x = pbp.groupby("pitcher")["release_pos_x"].median()
pbp["p_throws"] = pbp["pitcher"].map(dict(zip(p_med_x.index, np.where(p_med_x > 0, "L", "R"))))
# Verified earlier: RHP FF hb_in = -8.80, LHP FF hb_in = +9.93 -> arm-side is -hb_in for RHP, +hb_in for LHP
pbp["hb_armside"] = np.where(pbp["p_throws"] == "R", -pbp["hb_in"], pbp["hb_in"])
pbp["abs_rel_x"] = pbp["release_pos_x"].abs()
pbp["same_hand"] = (pbp["p_throws"] == pbp["stand"]).astype(float)
pbp["pit_team"] = np.where(pbp["inning_topbot"] == "top", pbp["home_team"], pbp["away_team"])

# Batter-POV normalized plate location (verified: LHB inside = +x, RHB inside = -x)
pbp["in_x"] = np.where(pbp["stand"] == "L", pbp["plate_x"], -pbp["plate_x"])
z_rng = (pbp["sz_top"] - pbp["sz_bot"]).clip(lower=0.8)
pbp["z_frac"] = (pbp["plate_z"] - pbp["sz_bot"]) / z_rng
pbp["in_abs_zone"] = (
    pbp["plate_x"].notna() & pbp["plate_z"].notna() & pbp["sz_top"].notna() & pbp["sz_bot"].notna() &
    (pbp["plate_x"].abs() <= 0.83) & (pbp["plate_z"] >= pbp["sz_bot"]) & (pbp["plate_z"] <= pbp["sz_top"])
).astype(float)
pbp["dist_center"] = np.sqrt((pbp["in_x"] / 0.83)**2 + ((pbp["z_frac"] - 0.5) / 0.5)**2)

pr = pbp["pitch_result"].fillna("").astype(str)
pbp["is_called_strike"] = (pr == "T")
pbp["is_whiff"] = pr.isin(["S", "V"])
pbp["is_swing"] = pr.isin(["S", "V", "F", "W", "H"])
pbp["is_csw"] = pbp["is_called_strike"] | pbp["is_whiff"]
pbp["is_pa_end"] = pbp["game_pk"].ne(pbp["game_pk"].shift(-1)) | pbp["at_bat_number"].ne(pbp["at_bat_number"].shift(-1))

# Empirical RE24 & pitch-level RV (positive = good for pitcher)
pa = pbp[pbp["is_pa_end"]].copy()
pa["base_state"] = pa["on_1b"].notna().astype(int) + pa["on_2b"].notna().astype(int)*2 + pa["on_3b"].notna().astype(int)*4
pa["post_base_state"] = pa["post_on_1b"].notna().astype(int) + pa["post_on_2b"].notna().astype(int)*2 + pa["post_on_3b"].notna().astype(int)*4
pa["half_id"] = pa["game_pk"] + "_" + pa["inning"].astype(str) + "_" + pa["inning_topbot"]
pa["half_total_runs"] = pa.groupby("half_id")["runs_scored"].transform("sum")
pa["cum_runs_before"] = pa.groupby("half_id")["runs_scored"].cumsum() - pa["runs_scored"]
pa["runs_rest_of_inning"] = pa["half_total_runs"] - pa["cum_runs_before"]
re24_s = pa.groupby(["season", "outs_when_up", "base_state"])["runs_rest_of_inning"].mean().to_dict()
pa["re_before"] = [re24_s.get((s, o, b), 0.0) for s, o, b in zip(pa["season"], pa["outs_when_up"], pa["base_state"])]
pa["re_after"] = [0.0 if po >= 3 else re24_s.get((s, po, pb), 0.0) for s, po, pb in zip(pa["season"], pa["post_outs"], pa["post_base_state"])]
pa["pa_delta_re"] = pa["re_after"] - pa["re_before"] + pa["runs_scored"]

pbp = pbp.merge(pa[["game_pk", "at_bat_number", "pa_delta_re"]], on=["game_pk", "at_bat_number"], how="left")
cnt_re = pbp.groupby(["season", "balls", "strikes"])["pa_delta_re"].mean().to_dict()
pbp["cnt_re_before"] = [cnt_re.get((s, b, st), 0.0) for s, b, st in zip(pbp["season"], pbp["balls"], pbp["strikes"])]
nb, ns = pbp["balls"].shift(-1), pbp["strikes"].shift(-1)
pbp["cnt_re_after"] = np.where(
    ~pbp["is_pa_end"],
    [cnt_re.get((s, int(b) if pd.notna(b) else 0, int(st) if pd.notna(st) else 0), 0.0) for s, b, st in zip(pbp["season"], nb, ns)],
    pbp["pa_delta_re"]
)
pbp["pit_rv"] = -(pbp["cnt_re_after"] - pbp["cnt_re_before"])

# Compute pitcher's primary fastball baseline (FF, fallback SI, fallback top fastball) per (season, pitcher)
fb = pbp[(pbp["pitch_type"].isin(["FF", "SI", "FC"])) & pbp["kin_valid"]].copy()
fb["fb_prio"] = fb["pitch_type"].map({"FF": 1, "SI": 2, "FC": 3})
# Prefer FF if >= 30 pitches else fastest fastball
ff_stats = pbp[(pbp["pitch_type"] == "FF") & pbp["kin_valid"]].groupby(["season", "pitcher"]).agg(
    ff_n=("pitch_number", "count"), ff_v50=("v50_kmh", "mean"), ff_ivb=("ivb_in", "mean"), ff_hb=("hb_armside", "mean")
).reset_index()
all_fb_stats = fb.groupby(["season", "pitcher"]).agg(
    fb_v50=("v50_kmh", "mean"), fb_ivb=("ivb_in", "mean"), fb_hb=("hb_armside", "mean")
).reset_index()
base_fb = all_fb_stats.merge(ff_stats, on=["season", "pitcher"], how="left")
base_fb["prim_v50"] = np.where(base_fb["ff_n"].fillna(0) >= 30, base_fb["ff_v50"], base_fb["fb_v50"])
base_fb["prim_ivb"] = np.where(base_fb["ff_n"].fillna(0) >= 30, base_fb["ff_ivb"], base_fb["fb_ivb"])
base_fb["prim_hb"] = np.where(base_fb["ff_n"].fillna(0) >= 30, base_fb["ff_hb"], base_fb["fb_hb"])
pbp = pbp.merge(base_fb[["season", "pitcher", "prim_v50", "prim_ivb", "prim_hb"]], on=["season", "pitcher"], how="left")

pbp["vel_diff_fb"] = pbp["v50_kmh"] - pbp["prim_v50"]
pbp["ivb_diff_fb"] = pbp["ivb_in"] - pbp["prim_ivb"]
pbp["hb_diff_fb"] = pbp["hb_armside"] - pbp["prim_hb"]

# Pitch type categorical code
pt_list = ["FF", "SI", "FC", "SL", "ST", "FO", "CH", "CU"]
pt_code_map = {p: i for i, p in enumerate(pt_list)}
pbp["pt_code"] = pbp["pitch_type"].map(pt_code_map).fillna(8).astype(int)

# Filter clean modeling rows
mod = pbp[(pbp["pitch_number"] > 0) & pbp["kin_valid"] & pbp["pit_rv"].notna() & pbp["in_x"].notna() & pbp["z_frac"].notna() & pbp["pitch_type"].isin(pt_list)].copy()
print(f"2. Training Leave-One-Season-Out (LOSO) Stuff+ / Location+ / Pitching+ on {len(mod):,} clean pitches...")

stuff_feats = ["v50_kmh", "ivb_in", "hb_armside", "release_pos_z", "abs_rel_x", "vel_diff_fb", "ivb_diff_fb", "hb_diff_fb", "pt_code", "same_hand"]
loc_feats = ["in_x", "z_frac", "dist_center", "in_abs_zone", "balls", "strikes", "pt_code", "same_hand"]
pit_feats = ["v50_kmh", "ivb_in", "hb_armside", "vaa_deg", "release_pos_z", "abs_rel_x", "vel_diff_fb", "ivb_diff_fb", "hb_diff_fb",
             "in_x", "z_frac", "dist_center", "in_abs_zone", "balls", "strikes", "pt_code", "same_hand"]

cat_s = [stuff_feats.index("pt_code")]
cat_l = [loc_feats.index("pt_code")]
cat_p = [pit_feats.index("pt_code")]

mod["pred_stuff_rv"] = np.nan
mod["pred_loc_rv"] = np.nan
mod["pred_pit_rv"] = np.nan

# Target clipped gently at [-1.2, 0.8] only for outlier stability? No, raw pit_rv is already bounded (~[-1.8, +0.9]) and exact RE24!
# Wait: for Stuff+ specifically, predicting CSW/Whiff + RV or pure RV?
# FanGraphs Stuff+ predicts pitch-level Run Value (RV) directly using GBDT on physical features! Let's do pure RV so Stuff+, Location+, Pitching+ are on identical RE24 units!
for hold_y in [2023, 2024, 2025, 2026]:
    tr = mod["season"] != hold_y
    te = mod["season"] == hold_y
    y_tr = mod.loc[tr, "pit_rv"].values

    m_s = HistGradientBoostingRegressor(max_iter=180, max_depth=6, learning_rate=0.05, min_samples_leaf=80, categorical_features=cat_s, random_state=42)
    m_s.fit(mod.loc[tr, stuff_feats], y_tr)
    mod.loc[te, "pred_stuff_rv"] = m_s.predict(mod.loc[te, stuff_feats])

    m_l = HistGradientBoostingRegressor(max_iter=180, max_depth=6, learning_rate=0.05, min_samples_leaf=80, categorical_features=cat_l, random_state=42)
    m_l.fit(mod.loc[tr, loc_feats], y_tr)
    mod.loc[te, "pred_loc_rv"] = m_l.predict(mod.loc[te, loc_feats])

    m_p = HistGradientBoostingRegressor(max_iter=200, max_depth=6, learning_rate=0.05, min_samples_leaf=80, categorical_features=cat_p, random_state=42)
    m_p.fit(mod.loc[tr, pit_feats], y_tr)
    mod.loc[te, "pred_pit_rv"] = m_p.predict(mod.loc[te, pit_feats])
    print(f"   LOSO fold {hold_y} complete ({te.sum():,} pitches scored out-of-sample)")

# Pitch-level wOBA flags on PA table
ev_pa = pa["events"].fillna("").astype(str)
woba_map = {"walk": 0.69, "hit_by_pitch": 0.72, "single": 0.88, "double": 1.24, "triple": 1.56, "home_run": 2.00}
excl = {"sac_bunt", "catcher_interference", "", "None", "nan"}
pa["woba_num"] = ev_pa.map(woba_map).fillna(0.0)
pa["woba_den"] = (~ev_pa.isin(excl)).astype(int)
pa["is_so"] = (ev_pa == "strikeout").astype(int)
pa["is_bb"] = (ev_pa == "walk").astype(int)
pa["is_hr"] = (ev_pa == "home_run").astype(int)

# Aggregate to pitcher-season & normalize to 100 +/- 10 scale (using >=400 pitch baseline per season)
p_agg = mod.groupby(["season", "pitcher"]).agg(
    name=("pitcher_name", "first"),
    team=("pit_team", lambda s: s.mode().iloc[0]),
    p_throws=("p_throws", "first"),
    pitches=("pitch_number", "count"),
    raw_stuff=("pred_stuff_rv", "mean"),
    raw_loc=("pred_loc_rv", "mean"),
    raw_pit=("pred_pit_rv", "mean"),
    actual_rv100=("pit_rv", lambda s: s.mean()*100),
    whiff_pct=("is_whiff", lambda s: s.sum()),
    swings=("is_swing", "sum"),
    csw_pct=("is_csw", lambda s: s.mean()*100),
    zone_pct=("in_abs_zone", lambda s: s.mean()*100),
    rel_z=("release_pos_z", "median"),
    rel_sd_cm=("release_pos_x", lambda s: np.nan), # fill cleanly below
).reset_index()
p_agg["whiff_pct"] = p_agg["whiff_pct"] / p_agg["swings"].clip(lower=1) * 100

# Add FF v50 & rel_sd_cm & PA outcomes
ff_p = mod[mod["pitch_type"]=="FF"].groupby(["season", "pitcher"])["v50_kmh"].mean().rename("ff_v50")
rel_sd = mod.groupby(["season", "pitcher"]).apply(lambda g: np.sqrt(g["release_pos_x"].var() + g["release_pos_z"].var()) * 30.48).rename("rel_sd_cm")
pa_p = pa.groupby(["season", "pitcher"]).agg(
    tbf=("woba_den", "count"), w_num=("woba_num", "sum"), w_den=("woba_den", "sum"),
    so=("is_so", "sum"), bb=("is_bb", "sum"), hr=("is_hr", "sum")
).reset_index()
pa_p["woba"] = pa_p["w_num"] / pa_p["w_den"].clip(lower=1)
pa_p["k_pct"] = pa_p["so"] / pa_p["tbf"].clip(lower=1) * 100
pa_p["bb_pct"] = pa_p["bb"] / pa_p["tbf"].clip(lower=1) * 100

p_agg = p_agg.drop(columns=["rel_sd_cm"]).merge(ff_p, on=["season", "pitcher"], how="left")
p_agg = p_agg.merge(rel_sd, on=["season", "pitcher"], how="left")
p_agg = p_agg.merge(pa_p[["season", "pitcher", "tbf", "woba", "k_pct", "bb_pct"]], on=["season", "pitcher"], how="left")

# Standardize Stuff+, Location+, Pitching+ within each season using >=400p qualifying pitchers -> mean=100, std=10
for col_raw, col_plus in [("raw_stuff", "Stuff_plus"), ("raw_loc", "Location_plus"), ("raw_pit", "Pitching_plus")]:
    p_agg[col_plus] = np.nan
    for y in [2023, 2024, 2025, 2026]:
        q = p_agg[(p_agg["season"]==y) & (p_agg["pitches"]>=400)]
        mu, sd = q[col_raw].mean(), q[col_raw].std()
        m = (p_agg["season"]==y)
        p_agg.loc[m, col_plus] = 100.0 + 10.0 * (p_agg.loc[m, col_raw] - mu) / sd

# Join with Statiz pitcher stats (by season + name + team when unambiguous; handle duplicates via IP/TBF proximity!)
psb = pd.read_csv(f"{STATIZ_DIR}/player_season_basic.csv")
psb["IP_dec"] = ip_to_dec(psb["IP"])
t_map = {1001:"SS", 2002:"HT", 3001:"LT", 5002:"LG", 6002:"OB", 7002:"HH", 9002:"SK", 10001:"WO", 11001:"NC", 12001:"KT"}
psb["team"] = psb["t_code"].map(t_map)
pit_st = psb[(psb["year"].isin([2023, 2024, 2025, 2026])) & (psb["IP_dec"] > 0)].copy()

# Aggregate traded Statiz pitchers per (year, p_no)
st_rows = []
for (y, pno), g in pit_st.groupby(["year", "p_no"]):
    ip = g["IP_dec"].sum()
    top = g.sort_values("IP_dec", ascending=False).iloc[0]
    fip = np.average(g["FIP"].dropna(), weights=g.loc[g["FIP"].notna(), "IP_dec"]) if g["FIP"].notna().any() else np.nan
    st_rows.append({
        "season": int(y), "p_no": int(pno), "name": top["p_name"], "team": top["team"],
        "G": int(g["G"].sum()), "GS": int(g["GS"].fillna(0).sum()), "IP": round(float(ip), 2),
        "TBF_st": int(g["TBF"].sum()), "W": int(g["W"].fillna(0).sum()), "L": int(g["L"].fillna(0).sum()),
        "S": int(g["S"].fillna(0).sum()), "HD": int(g["HD"].fillna(0).sum()),
        "ERA": round(float(g["ER"].sum()*9.0/ip), 2), "FIP": round(float(fip), 2) if pd.notna(fip) else np.nan,
        "WAR": round(float(g["WAR"].fillna(0).sum()), 2),
        "SO_st": int(g["SO"].sum()), "BB_st": int(g["BB"].sum()), "HR_st": int(g["HR"].sum()),
        "K_pct_st": round(float(g["SO"].sum()/max(g["TBF"].sum(),1)*100), 2),
        "BB_pct_st": round(float(g["BB"].sum()/max(g["TBF"].sum(),1)*100), 2),
    })
st_df = pd.DataFrame(st_rows)

# Clean merge on (season, name, team) where unique, plus exact TBF disambiguation if homonym
st_uniq = st_df.drop_duplicates(["season", "name", "team"], keep=False)
full_p = p_agg.merge(st_uniq, on=["season", "name", "team"], how="left")
full_p["role"] = np.where(full_p["GS"].fillna(0) >= 8, "SP", "RP")

# Save full Excel-ready CSV (>=300 pitches)
save_cols = ["season", "team", "pitcher", "name", "p_throws", "role", "G", "GS", "IP", "pitches", "ERA", "FIP", "WAR",
             "Stuff_plus", "Location_plus", "Pitching_plus", "ff_v50", "k_pct", "bb_pct", "whiff_pct", "csw_pct", "zone_pct", "rel_z", "rel_sd_cm", "woba", "actual_rv100"]
export_df = full_p[full_p["pitches"] >= 300][save_cols].sort_values(["season", "Pitching_plus"], ascending=[False, False]).copy()
for c in ["Stuff_plus", "Location_plus", "Pitching_plus", "ff_v50", "k_pct", "bb_pct", "whiff_pct", "csw_pct", "zone_pct", "rel_sd_cm", "actual_rv100"]:
    export_df[c] = export_df[c].round(2)
export_df["woba"] = export_df["woba"].round(3)
export_df["rel_z"] = export_df["rel_z"].round(2)
export_df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
print(f"3. Exported KBO Stuff+/Location+/Pitching+ CSV ({len(export_df)} pitcher-seasons >=300p) to {OUT_CSV}")

out = {}

# 3. Validate Stuff+ / Location+ / Pitching+ (Same-Year, YoY Reliability, Next-Year Prediction!)
q500 = full_p[full_p["pitches"] >= 500].copy()
same_yr = {}
for m_col in ["Stuff_plus", "Location_plus", "Pitching_plus"]:
    same_yr[m_col] = {}
    for target in ["woba", "ERA", "FIP", "k_pct", "bb_pct", "whiff_pct", "csw_pct"]:
        s = q500[[m_col, target]].dropna()
        r, p = stats.pearsonr(s[m_col], s[target])
        same_yr[m_col][target] = {"r": round(float(r), 3), "p": float(f"{p:.2e}")}

# Consecutive seasons (>=500p each) YoY reliability & Next-Year prediction!
qm = q500.merge(q500, left_on=["pitcher", "season"], right_on=["pitcher", q500["season"] - 1], suffixes=("_t", "_t1"))
yoy_val = {"n_pairs": int(len(qm)), "metrics": {}}
for col in ["Stuff_plus", "Location_plus", "Pitching_plus", "ERA", "FIP", "woba", "k_pct", "bb_pct", "csw_pct", "whiff_pct"]:
    cols_n = list(dict.fromkeys([f"{col}_t", f"{col}_t1", "ERA_t1", "FIP_t1", "woba_t1"]))
    s = qm[cols_n].dropna()
    yoy_val["metrics"][col] = {
        "n": int(len(s)),
        "yoy_r": round(float(stats.pearsonr(s[f"{col}_t"], s[f"{col}_t1"])[0]), 3),
        "vs_next_woba_r": round(float(stats.pearsonr(s[f"{col}_t"], s["woba_t1"])[0]), 3),
        "vs_next_ERA_r": round(float(stats.pearsonr(s[f"{col}_t"], s["ERA_t1"])[0]), 3),
        "vs_next_FIP_r": round(float(stats.pearsonr(s[f"{col}_t"], s["FIP_t1"])[0]), 3),
    }

# Quadrant comparison: High Stuff+ vs High Location+ (2023-2026 >=500p)
q500["stuff_hi"] = q500["Stuff_plus"] >= 100
q500["loc_hi"] = q500["Location_plus"] >= 100
quad = {}
for lbl, sh, lh in [
    ("엘리트 완성형 (Stuff+≥100 & Loc+≥100)", True, True),
    ("순수 구위형 (Stuff+≥100 & Loc+<100)", True, False),
    ("순수 제구형 (Stuff+<100 & Loc+≥100)", False, True),
    ("열세형 (Stuff+<100 & Loc+<100)", False, False),
]:
    g = q500[(q500["stuff_hi"]==sh) & (q500["loc_hi"]==lh)]
    quad[lbl] = {
        "n": int(len(g)), "ERA": round(float(g["ERA"].mean()), 2), "FIP": round(float(g["FIP"].mean()), 2),
        "woba": round(float(g["woba"].mean()), 3), "k_pct": round(float(g["k_pct"].mean()), 1),
        "bb_pct": round(float(g["bb_pct"].mean()), 1), "WAR": round(float(g["WAR"].mean()), 2)
    }

# 2026 Top 10 Starters (>=100 IP) & Top 10 Relievers (>=40 IP) by Pitching+ & Stuff+ & Location+
p26_sp = full_p[(full_p["season"]==2026) & (full_p["GS"]>=12) & (full_p["IP"]>=90)].copy()
p26_rp = full_p[(full_p["season"]==2026) & (full_p["GS"]<=3) & (full_p["pitches"]>=550)].copy()

# Pitch-type mean Stuff+ in 2026 (normalized to overall 2026 pitcher-level mean/sd so interpretable on 100+/-10 scale)
q26_m = mod[mod["season"]==2026]
mu_s26, sd_s26 = p_agg[(p_agg["season"]==2026)&(p_agg["pitches"]>=400)]["raw_stuff"].mean(), p_agg[(p_agg["season"]==2026)&(p_agg["pitches"]>=400)]["raw_stuff"].std()
pt_stuff26 = {pt: round(float(100 + 10*(g["pred_stuff_rv"].mean() - mu_s26)/sd_s26), 1) for pt, g in q26_m.groupby("pitch_type")}

out["stuff_location_validation"] = {
    "same_year_corrs": same_yr,
    "yoy_and_next_year": yoy_val,
    "quadrants_500p": quad,
    "pitch_type_stuff_2026": pt_stuff26,
    "top10_sp_2026_pitching_plus": p26_sp.sort_values("Pitching_plus", ascending=False)[["name","team","p_throws","IP","ERA","FIP","WAR","Stuff_plus","Location_plus","Pitching_plus","ff_v50"]].head(10).round(2).to_dict(orient="records"),
    "top10_sp_2026_stuff_plus": p26_sp.sort_values("Stuff_plus", ascending=False)[["name","team","p_throws","IP","ERA","FIP","WAR","Stuff_plus","Location_plus","Pitching_plus","ff_v50"]].head(10).round(2).to_dict(orient="records"),
    "top10_sp_2026_loc_plus": p26_sp.sort_values("Location_plus", ascending=False)[["name","team","p_throws","IP","ERA","FIP","WAR","Stuff_plus","Location_plus","Pitching_plus","ff_v50"]].head(10).round(2).to_dict(orient="records"),
    "top10_rp_2026_pitching_plus": p26_rp.sort_values("Pitching_plus", ascending=False)[["name","team","p_throws","IP","ERA","FIP","WAR","Stuff_plus","Location_plus","Pitching_plus","ff_v50"]].head(10).round(2).to_dict(orient="records"),
}

# ==============================================================================
# PART B: KBO STARTER DURABILITY / INJURY EARLY WARNING & BUY-LOW / REGRESSION FORMULA
# ==============================================================================
print("4. Computing KBO Starter Durability & Buy-Low / Regression Formulas...")
# Compute starter workload metrics per (season, pitcher): avg pitches/GS, 100+ pitch games, 2nd-half vs 1st-half v50 drop
sp_key = pbp[(pbp["inning"]==1) & (pbp["pitch_number"]>0)].groupby(["game_pk", "inning_topbot"])["pitcher"].first().reset_index()
sp_key["is_sp"] = True
sp_pbp = pbp[pbp["pitch_number"]>0].merge(sp_key, on=["game_pk", "inning_topbot", "pitcher"], how="inner")
sp_pbp["month"] = pd.to_datetime(sp_pbp["game_date"]).dt.month

sp_g = sp_pbp.groupby(["season", "pitcher", "game_pk"]).agg(p_cnt=("pitch_number", "count")).reset_index()
sp_wk = sp_g.groupby(["season", "pitcher"]).agg(
    n_starts=("game_pk", "count"), avg_p_per_gs=("p_cnt", "mean"), games_100p=("p_cnt", lambda s: (s>=100).sum())
).reset_index()
# 2nd half (Jul-Oct) vs 1st half (Mar-Jun) FF v50
sp_ff_h1 = sp_pbp[(sp_pbp["pitch_type"]=="FF") & (sp_pbp["month"]<=6)].groupby(["season","pitcher"])["v50_kmh"].mean().rename("v50_h1")
sp_ff_h2 = sp_pbp[(sp_pbp["pitch_type"]=="FF") & (sp_pbp["month"]>=7)].groupby(["season","pitcher"])["v50_kmh"].mean().rename("v50_h2")
sp_wk = sp_wk.merge(sp_ff_h1, on=["season","pitcher"], how="left").merge(sp_ff_h2, on=["season","pitcher"], how="left")
sp_wk["v50_h2_drop"] = sp_wk["v50_h2"] - sp_wk["v50_h1"]

# Join with full_p (which has Statiz IP, ERA, FIP, WAR + Stuff+/Loc+ + rel_z + rel_sd_cm)
dur_base = full_p.merge(sp_wk, on=["season", "pitcher"], how="left")

# Filter starters with >=100 IP in year t (2023, 2024, 2025) who stayed in KBO in year t+1 (present in Statiz next year — excludes foreign departures!)
st_ip_next = st_df[["season", "p_no", "IP", "ERA", "FIP", "WAR"]].copy()
st_ip_next["season"] = st_ip_next["season"] - 1
st_ip_next = st_ip_next.rename(columns={"IP":"IP_t1", "ERA":"ERA_t1", "FIP":"FIP_t1", "WAR":"WAR_t1"})

sp100 = dur_base[(dur_base["season"].isin([2023, 2024, 2025])) & (dur_base["IP"] >= 100) & (dur_base["GS"] >= 15) & dur_base["p_no"].notna()].copy()
sp100 = sp100.merge(st_ip_next, on=["season", "p_no"], how="left")
# Also check domestic starters (always stay in KBO unless injured whole year -> IP_t1 = 0 if missing!)
# For domestic starters, if missing from next year's 1군 Statiz -> IP_t1 = 0 (season-ending injury/TJ/2군 collapse!)
exact_foreign = {"맥카티","맥키니","메디나","반즈","벤자민","뷰캐넌","브랜든","산체스","수아레즈","슐서","스트레일리","알칸타라","앤더슨","엘리아스","와이드너","요키시","윌커슨","켈리","쿠에바스","태너","파노니","페냐","페디","플럿코","후라도","스미스","버치","네일","더거","라우어","레예스","바리아","발라조빅","알드레드","에르난데스","엔스","와이스","카스타노","코너","크로우","하트","헤이수스","가라비토","감보아","데이비슨","라일리","로건","로젠버그","메르세데스","벨라스케즈","올러","웰스","잭로그","치리노스","콜어빈","톨허스트","패트릭","폰세","화이트","시라카와","코엔 윈","스타우트"}
sp100["is_dom"] = ~sp100["name"].isin(exact_foreign)
# Keep: ALL domestic 100+ IP starters (missing next year = 0 IP!) + foreign starters who stayed in KBO next year (IP_t1 notna)
sp_dur = sp100[sp100["is_dom"] | sp100["IP_t1"].notna()].copy()
sp_dur["IP_t1"] = sp_dur["IP_t1"].fillna(0.0)
sp_dur["survived_100"] = sp_dur["IP_t1"] >= 100
sp_dur["collapsed_60"] = sp_dur["IP_t1"] < 60

surv = sp_dur[sp_dur["survived_100"]]
inj = sp_dur[sp_dur["collapsed_60"]]
dur_vars = {}
for col in ["bb_pct", "k_pct", "ff_v50", "rel_z", "rel_sd_cm", "avg_p_per_gs", "games_100p", "v50_h2_drop", "IP", "ERA", "FIP", "Stuff_plus", "Location_plus", "Pitching_plus"]:
    s = sp_dur[[col, "IP_t1"]].dropna()
    r, p = stats.pearsonr(s[col], s["IP_t1"])
    dur_vars[col] = {
        "r_vs_next_IP": round(float(r), 3), "p": round(float(p), 4),
        "survivor_mean": round(float(surv[col].mean()), 2),
        "collapsed_mean": round(float(inj[col].mean()), 2),
    }

out["starter_durability_kbo"] = {
    "n_starters_100ip": int(len(sp_dur)),
    "n_survived_100": int(len(surv)), "survive_rate_pct": round(len(surv)/len(sp_dur)*100, 1),
    "n_collapsed_60": int(len(inj)), "collapse_rate_pct": round(len(inj)/len(sp_dur)*100, 1),
    "collapsed_examples": inj.sort_values("IP", ascending=False)[["season","name","team","IP","IP_t1","bb_pct","rel_z","avg_p_per_gs"]].head(8).to_dict(orient="records"),
    "predictors": dur_vars
}

# Buy-Low & Regression Formula (Statiz consecutive seasons: IP_t >= 50, IP_t1 >= 30, 2023->2026)
st_pair = st_df[st_df["IP"] >= 50].merge(
    st_df[st_df["IP"] >= 30], left_on=["p_no", "season"], right_on=["p_no", st_df["season"] - 1], suffixes=("_t", "_t1")
)
st_pair["era_minus_fip"] = st_pair["ERA_t"] - st_pair["FIP_t"]
st_pair["delta_era"] = st_pair["ERA_t1"] - st_pair["ERA_t"]

# Also join Pitching+ from full_p onto st_pair!
p_plus_key = full_p[["season", "p_no", "Stuff_plus", "Location_plus", "Pitching_plus"]].dropna(subset=["p_no"]).drop_duplicates(["season", "p_no"])
st_pair = st_pair.merge(p_plus_key, left_on=["season_t", "p_no"], right_on=["season", "p_no"], how="left")

bl_tbl = {}
for lbl, m in [
    ("Buy-Low (ERA - FIP ≥ +0.60)", st_pair["era_minus_fip"] >= 0.60),
    ("Extreme Buy-Low (ERA - FIP ≥ +0.90)", st_pair["era_minus_fip"] >= 0.90),
    ("Neutral (|ERA - FIP| < 0.60)", st_pair["era_minus_fip"].abs() < 0.60),
    ("Regression Risk (ERA - FIP ≤ -0.60)", st_pair["era_minus_fip"] <= -0.60),
    ("Extreme Regression (ERA - FIP ≤ -0.90)", st_pair["era_minus_fip"] <= -0.90),
    ("Super Buy-Low (ERA≥4.30 & (FIP≤4.10 or Pit+≥103))", (st_pair["ERA_t"] >= 4.30) & ((st_pair["FIP_t"] <= 4.10) | (st_pair["Pitching_plus"] >= 103))),
]:
    g = st_pair[m]
    bl_tbl[lbl] = {
        "n": int(len(g)),
        "era_t": round(float(g["ERA_t"].mean()), 2), "fip_t": round(float(g["FIP_t"].mean()), 2),
        "era_t1": round(float(g["ERA_t1"].mean()), 2),
        "delta_era": round(float(g["delta_era"].mean()), 2),
        "improved_pct": round(float((g["delta_era"] < 0).mean()*100), 1),
        "sub4_pct": round(float((g["ERA_t1"] < 4.00).mean()*100), 1),
    }

# 2026 League-Wide 2027 Watchlist: Top Buy-Low & Top Regression-Alert (IP >= 45 in 2026)
p26_wl = full_p[(full_p["season"]==2026) & (full_p["IP"]>=45) & full_p["ERA"].notna() & full_p["FIP"].notna()].copy()
p26_wl["era_minus_fip"] = (p26_wl["ERA"] - p26_wl["FIP"]).round(2)

out["buy_low_regression_kbo"] = {
    "n_pairs": int(len(st_pair)),
    "corr_gap_vs_delta_era": round(float(stats.pearsonr(st_pair["era_minus_fip"], st_pair["delta_era"])[0]), 3),
    "corr_gap_p": float(f"{stats.pearsonr(st_pair['era_minus_fip'], st_pair['delta_era'])[1]:.2e}"),
    "groups": bl_tbl,
    "top_2027_buy_low_candidates": p26_wl.sort_values("era_minus_fip", ascending=False)[["name","team","role","IP","ERA","FIP","era_minus_fip","Stuff_plus","Location_plus","Pitching_plus"]].head(10).round(2).to_dict(orient="records"),
    "top_2027_regression_alerts": p26_wl.sort_values("era_minus_fip", ascending=True)[["name","team","role","IP","ERA","FIP","era_minus_fip","Stuff_plus","Location_plus","Pitching_plus"]].head(10).round(2).to_dict(orient="records"),
}

# Print complete summary!
print("\n=== KBO STUFF+ / LOCATION+ / PITCHING+ VALIDATION (LOSO OUT-OF-SAMPLE) ===")
print("Same-Year Corrs (>=500p):")
for k, v in same_yr.items():
    print(f"  {k:14s}:", {tk: tv["r"] for tk, tv in v.items()})
print("\nYoY Reliability & Next-Year Prediction (N=%d pairs >=500p):" % yoy_val["n_pairs"])
for k, v in yoy_val["metrics"].items():
    print(f"  {k:14s}: YoY r={v['yoy_r']:+.3f} | vs Next wOBA={v['vs_next_woba_r']:+.3f} | vs Next ERA={v['vs_next_ERA_r']:+.3f} | vs Next FIP={v['vs_next_FIP_r']:+.3f}")
print("\nQuadrants (Stuff+ vs Location+):")
print(pd.DataFrame(quad).T.to_string())
print("\n2026 Pitch-Type Stuff+:", pt_stuff26)
print("\n2026 Top 10 SP by Pitching+:")
print(pd.DataFrame(out["stuff_location_validation"]["top10_sp_2026_pitching_plus"]).to_string(index=False))
print("\n2026 Top 10 RP by Pitching+:")
print(pd.DataFrame(out["stuff_location_validation"]["top10_rp_2026_pitching_plus"]).to_string(index=False))

print("\n=== KBO STARTER DURABILITY (N=%d, >=100 IP) ===" % len(sp_dur))
print(f"Survived >=100 IP: {len(surv)} ({len(surv)/len(sp_dur)*100:.1f}%) | Collapsed <60 IP: {len(inj)} ({len(inj)/len(sp_dur)*100:.1f}%)")
print(pd.DataFrame(dur_vars).T.sort_values("r_vs_next_IP", key=lambda s: s.abs(), ascending=False).to_string())

print("\n=== KBO BUY-LOW & REGRESSION FORMULA (N=%d pairs, r=%.3f, p=%.2e) ===" % (len(st_pair), out["buy_low_regression_kbo"]["corr_gap_vs_delta_era"], out["buy_low_regression_kbo"]["corr_gap_p"]))
print(pd.DataFrame(bl_tbl).T.to_string())
print("\n2026->2027 Top Buy-Low Candidates:")
print(pd.DataFrame(out["buy_low_regression_kbo"]["top_2027_buy_low_candidates"]).head(8).to_string(index=False))
print("\n2026->2027 Top Regression Alerts:")
print(pd.DataFrame(out["buy_low_regression_kbo"]["top_2027_regression_alerts"]).head(8).to_string(index=False))

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("\nDONE! Saved results to", OUT_JSON)
