import pathlib
import os, re, json, warnings
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

warnings.filterwarnings("ignore")

PBP_DIR = os.environ.get("KBO_PBP_DIR", "data_raw/hf_kbo_pbp")
STATIZ_DIR = os.environ.get("KBO_STATIZ_DIR", "data_raw/statiz_tables")
OUT_JSON = str(pathlib.Path(__file__).resolve().parents[1] / "outputs" / "data" / "pure_kbo_deep_trends.json")

def ip_to_dec(s):
    s = pd.to_numeric(s, errors="coerce")
    w = np.floor(s)
    return w + np.round((s - w) * 10.0) / 3.0

print("Loading 2023-2026 KBO PBP & Statiz...")
dfs = []
for y in [2023, 2024, 2025, 2026]:
    df = pd.read_parquet(f"{PBP_DIR}/kbo_pbp_{y}.parquet")
    df["season"] = y
    dfs.append(df)
pbp = pd.concat(dfs, ignore_index=True)
pbp = pbp.sort_values(["season", "game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)

# Kinematics & derived metrics
pbp["kin_valid"] = (pbp["az"] < 0) & (pbp["az"] > -65) & (pbp["vy0"] < -50) & pbp["vy0"].notna()
pbp["v50_kmh"] = np.where(pbp["kin_valid"], np.abs(pbp["vy0"]) * 1.09728, np.nan)
pbp["rep_kmh"] = pbp["release_speed_kmh"].astype(float)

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

pbp["in_abs_zone"] = (
    pbp["plate_x"].notna() & pbp["plate_z"].notna() & pbp["sz_top"].notna() & pbp["sz_bot"].notna() &
    (pbp["plate_x"].abs() <= 0.83) & (pbp["plate_z"] >= pbp["sz_bot"]) & (pbp["plate_z"] <= pbp["sz_top"])
)
pr = pbp["pitch_result"].fillna("").astype(str)
pbp["is_called_strike"] = (pr == "T")
pbp["is_whiff"] = pr.isin(["S", "V"])
pbp["is_foul"] = pr.isin(["F", "W"])
pbp["is_in_play"] = (pr == "H")
pbp["is_swing"] = pr.isin(["S", "V", "F", "W", "H"])
pbp["is_csw"] = pbp["is_called_strike"] | pbp["is_whiff"]
pbp["is_pa_end"] = pbp["game_pk"].ne(pbp["game_pk"].shift(-1)) | pbp["at_bat_number"].ne(pbp["at_bat_number"].shift(-1))
pbp["pit_team"] = np.where(pbp["inning_topbot"] == "top", pbp["home_team"], pbp["away_team"])
pbp["bat_team"] = np.where(pbp["inning_topbot"] == "top", pbp["away_team"], pbp["home_team"])

p_med_x = pbp.groupby("pitcher")["release_pos_x"].median()
pbp["p_throws"] = pbp["pitcher"].map(dict(zip(p_med_x.index, np.where(p_med_x > 0, "L", "R"))))

# Empirical RE24 & P(R>=1)
pa = pbp[pbp["is_pa_end"]].copy()
pa["base_state"] = pa["on_1b"].notna().astype(int) + pa["on_2b"].notna().astype(int)*2 + pa["on_3b"].notna().astype(int)*4
pa["post_base_state"] = pa["post_on_1b"].notna().astype(int) + pa["post_on_2b"].notna().astype(int)*2 + pa["post_on_3b"].notna().astype(int)*4
pa["half_id"] = pa["game_pk"] + "_" + pa["inning"].astype(str) + "_" + pa["inning_topbot"]
pa["half_total_runs"] = pa.groupby("half_id")["runs_scored"].transform("sum")
pa["cum_runs_before"] = pa.groupby("half_id")["runs_scored"].cumsum() - pa["runs_scored"]
pa["runs_rest_of_inning"] = pa["half_total_runs"] - pa["cum_runs_before"]
pa["scored_rest"] = (pa["runs_rest_of_inning"] > 0).astype(int)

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
pbp.loc[pbp["pitch_number"] == 0, "pit_rv"] = np.nan

ev_pa = pa["events"].fillna("").astype(str)
woba_map = {"walk": 0.69, "hit_by_pitch": 0.72, "single": 0.88, "double": 1.24, "triple": 1.56, "home_run": 2.00}
excl = {"sac_bunt", "catcher_interference", "", "None", "nan"}
pa["woba_num"] = ev_pa.map(woba_map).fillna(0.0)
pa["woba_den"] = (~ev_pa.isin(excl)).astype(int)
pa["is_ab"] = (~ev_pa.isin({"walk", "hit_by_pitch", "sac_fly", "sac_bunt", "catcher_interference", "", "None", "nan"})).astype(int)
pa["is_hit"] = ev_pa.isin({"single", "double", "triple", "home_run"}).astype(int)
pa["is_2b"] = (ev_pa == "double").astype(int)
pa["is_hr"] = (ev_pa == "home_run").astype(int)
pa["is_bb"] = (ev_pa == "walk").astype(int)
pa["is_so"] = (ev_pa == "strikeout").astype(int)
pa["is_sac_bunt"] = (ev_pa == "sac_bunt").astype(int)
pa["is_bip"] = ev_pa.isin({"single", "double", "triple", "home_run", "field_out", "double_play", "triple_play", "sac_fly", "field_error", "fielders_choice"}).astype(int)
pa["tb"] = (ev_pa=="single").astype(int) + 2*pa["is_2b"] + 3*(ev_pa=="triple").astype(int) + 4*pa["is_hr"]

out = {}

# ==============================================================================
# 1. ABS ZONE GEOMETRY SHIFT & RUN-SCORING DECOMPOSITION & WEATHER & GAME TIME
# ==============================================================================
abs_geom = {}
for y in [2023, 2024, 2025, 2026]:
    sub = pbp[(pbp["season"] == y) & (pbp["pitch_number"] > 0)]
    spa = pa[pa["season"] == y]
    bip = spa["is_bip"].sum()
    hr = spa["is_hr"].sum()
    b2 = spa["is_2b"].sum()
    # Check physical ABS box heights in ft & cm!
    abs_geom[str(y)] = {
        "sz_top_ft": round(float(sub["sz_top"].mean()), 4),
        "sz_bot_ft": round(float(sub["sz_bot"].mean()), 4),
        "sz_height_cm": round(float((sub["sz_top"] - sub["sz_bot"]).mean() * 30.48), 2),
        "sz_top_cm": round(float(sub["sz_top"].mean() * 30.48), 2),
        "sz_bot_cm": round(float(sub["sz_bot"].mean() * 30.48), 2),
        "pitches_per_pa": round(float(len(sub) / len(spa)), 3),
        "hr_per_bip_pct": round(float(hr / max(bip, 1) * 100), 2),
        "2b_per_bip_pct": round(float(b2 / max(bip, 1) * 100), 2),
        "sac_bunts": int(spa["is_sac_bunt"].sum()),
        "sac_bunt_per_g": round(float(spa["is_sac_bunt"].sum() / sub["game_pk"].nunique()), 2),
    }
out["abs_geom_and_ball_restitution"] = abs_geom

# Weather, Temperature & Game Duration from Statiz games_boxscore_info.csv
gbi = pd.read_csv(f"{STATIZ_DIR}/games_boxscore_info.csv")
gbi = gbi[gbi["year"].isin([2023, 2024, 2025, 2026]) & (gbi["leagueType"] == 10100)].drop_duplicates("s_no").copy()
gbi["start_dt"] = pd.to_datetime(gbi["startTime"], errors="coerce")
gbi["end_dt"] = pd.to_datetime(gbi["endTime"], errors="coerce")
gbi["dur_min"] = (gbi["end_dt"] - gbi["start_dt"]).dt.total_seconds() / 60.0
gbi["tot_runs"] = pd.to_numeric(gbi["homeScore"], errors="coerce") + pd.to_numeric(gbi["awayScore"], errors="coerce")
gbi["temp"] = pd.to_numeric(gbi["temperature"], errors="coerce")
gbi["hum"] = pd.to_numeric(gbi["humidity"], errors="coerce")
gbi["score_diff"] = (pd.to_numeric(gbi["homeScore"], errors="coerce") - pd.to_numeric(gbi["awayScore"], errors="coerce")).abs()
# Filter reasonable 9-inning/regular durations (100 to 360 min)
gbi_dur = gbi[(gbi["dur_min"] >= 100) & (gbi["dur_min"] <= 360)].copy()

out["game_duration_yearly"] = {
    str(y): {
        "games": int(len(g)), "avg_min": round(float(g["dur_min"].mean()), 1),
        "med_min": round(float(g["dur_min"].median()), 1),
        "one_run_share_pct": round(float((g["score_diff"] == 1).mean() * 100), 1),
        "blowout_5plus_pct": round(float((g["score_diff"] >= 5).mean() * 100), 1),
    } for y, g in gbi_dur.groupby("year")
}

# Temperature impact on scoring (2023-2026 all outdoor/regular games)
gbi_t = gbi[gbi["temp"].notna() & (gbi["temp"] > -5) & (gbi["temp"] < 45) & gbi["tot_runs"].notna()].copy()
gbi_t["temp_bin"] = pd.cut(gbi_t["temp"], bins=[-10, 18, 24, 29, 50], labels=["<18°C (초봄·가을)", "18–24°C (쾌적)", "24–29°C (초여름)", "29°C+ (폭염)"])
r_temp, p_temp = stats.pearsonr(gbi_t["temp"], gbi_t["tot_runs"])
out["temperature_scoring_effect"] = {
    "r_temp_runs": round(float(r_temp), 3), "p_temp_runs": float(f"{p_temp:.2e}"),
    "bins": {str(b): {"games": int(len(g)), "avg_runs": round(float(g["tot_runs"].mean()), 2)} for b, g in gbi_t.groupby("temp_bin", observed=False)}
}

# Monthly League Curve (2023-2026 pooled)
pbp["month"] = pd.to_datetime(pbp["game_date"]).dt.month
pa["month"] = pd.to_datetime(pa["game_date"]).dt.month
mo_curve = {}
for m in [3, 4, 5, 6, 7, 8, 9, 10]:
    gp = pbp[(pbp["month"] == m) & (pbp["pitch_number"] > 0)]
    gpa = pa[pa["month"] == m]
    if len(gp) < 5000: continue
    gc = gp["game_pk"].nunique()
    ff = gp[gp["pitch_type"] == "FF"]
    mo_curve[str(m)] = {
        "games": int(gc), "r_per_g": round(float(gpa["runs_scored"].sum() / gc), 2),
        "hr_per_g": round(float(gpa["is_hr"].sum() / gc), 2),
        "ff_v50": round(float(ff["v50_kmh"].mean()), 2),
        "zone_pct": round(float(gp["in_abs_zone"].mean() * 100), 2),
        "bb_pct": round(float(gpa["is_bb"].mean() * 100), 2),
        "k_pct": round(float(gpa["is_so"].mean() * 100), 2),
        "woba": round(float(gpa["woba_num"].sum() / max(gpa["woba_den"].sum(), 1)), 3),
    }
out["monthly_league_curve_2023_2026"] = mo_curve

# ==============================================================================
# 2. 3D ARM-SLOT / SIDEARM & SUBMARINE SURVIVAL UNDER ABS + DEAD-ZONE REVERSAL
# ==============================================================================
# Pitcher-season median release_pos_z & |release_pos_x|
p_slot = pbp[(pbp["pitch_number"] > 0) & pbp["release_pos_z"].notna()].groupby(["season", "pitcher"]).agg(
    rel_z=("release_pos_z", "median"),
    abs_rel_x=("release_pos_x", lambda s: s.abs().median()),
    n=("pitch_number", "count")
).reset_index()
p_slot["slot"] = np.where(p_slot["rel_z"] < 5.0, "Submarine/Sidearm (<5.0ft)",
                 np.where(p_slot["rel_z"] < 5.6, "Low-3/4 (5.0–5.6ft)",
                 np.where(p_slot["rel_z"] < 6.1, "Mid-3/4 (5.6–6.1ft)", "High Overhand (≥6.1ft)")))

pbp_sl = pbp[pbp["pitch_number"] > 0].merge(p_slot[["season", "pitcher", "slot", "rel_z"]], on=["season", "pitcher"], how="inner")
pa_sl = pa.merge(p_slot[["season", "pitcher", "slot"]], on=["season", "pitcher"], how="inner")

slot_yr = {}
for y in [2023, 2024, 2025, 2026]:
    slot_yr[str(y)] = {}
    sp_y = pbp_sl[pbp_sl["season"] == y]
    pa_y = pa_sl[pa_sl["season"] == y]
    tot_p = len(sp_y)
    for sl in ["Submarine/Sidearm (<5.0ft)", "Low-3/4 (5.0–5.6ft)", "Mid-3/4 (5.6–6.1ft)", "High Overhand (≥6.1ft)"]:
        gp, gpa = sp_y[sp_y["slot"] == sl], pa_y[pa_y["slot"] == sl]
        slot_yr[str(y)][sl] = {
            "share_pct": round(len(gp) / tot_p * 100, 2),
            "n_pitchers_200p": int((gp.groupby("pitcher").size() >= 200).sum()),
            "woba": round(float(gpa["woba_num"].sum()/max(gpa["woba_den"].sum(),1)), 3),
            "k_pct": round(float(gpa["is_so"].mean()*100), 1),
            "bb_pct": round(float(gpa["is_bb"].mean()*100), 1),
            "hr_pct": round(float(gpa["is_hr"].mean()*100), 2),
            "whiff_pct": round(float(gp["is_whiff"].sum()/max(gp["is_swing"].sum(),1)*100), 1),
            "rv100": round(float(gp["pit_rv"].mean()*100), 3),
        }
out["arm_slot_yearly"] = slot_yr

# Arm-Slot x Pitch-Type RV/100 Matrix (ABS Era 2024-2026)
abs_pbp = pbp_sl[pbp_sl["season"].isin([2024, 2025, 2026])]
slot_pt = {}
for sl in ["Submarine/Sidearm (<5.0ft)", "Low-3/4 (5.0–5.6ft)", "Mid-3/4 (5.6–6.1ft)", "High Overhand (≥6.1ft)"]:
    slot_pt[sl] = {}
    gsl = abs_pbp[abs_pbp["slot"] == sl]
    for pt in ["FF", "SI", "FC", "SL", "ST", "FO", "CH", "CU"]:
        g = gsl[gsl["pitch_type"] == pt]
        if len(g) >= 300:
            slot_pt[sl][pt] = {"n": int(len(g)), "rv100": round(float(g["pit_rv"].mean()*100), 3),
                               "whiff_pct": round(float(g["is_whiff"].sum()/max(g["is_swing"].sum(),1)*100), 1)}
out["arm_slot_pitch_matrix_abs"] = slot_pt

# Velocity Dead-Zone Reversal in KBO (ABS era 2024-2026, FF >= 200 pitches per pitcher-season)
ff_abs = abs_pbp[(abs_pbp["pitch_type"] == "FF") & abs_pbp["ivb_in"].notna() & abs_pbp["v50_kmh"].notna()].copy()
ff_ps = ff_abs.groupby(["season", "pitcher"]).agg(
    name=("pitcher_name", "first"), n=("pitch_number", "count"),
    v50=("v50_kmh", "mean"), ivb=("ivb_in", "mean"), vaa=("vaa_deg", "mean"),
    rel_z=("release_pos_z", "median"), rv100=("pit_rv", lambda s: s.mean()*100),
    whiff=("is_whiff", "sum"), sw=("is_swing", "sum")
).reset_index()
ff_ps = ff_ps[(ff_ps["n"] >= 200) & (ff_ps["rel_z"] >= 5.0)].copy()  # exclude submarine from FF ride model
ff_ps["whiff_pct"] = ff_ps["whiff"] / ff_ps["sw"].clip(lower=1) * 100
# Regress iVB on rel_z -> Slot-Residual iVB!
slope_ivb, int_ivb = np.polyfit(ff_ps["rel_z"], ff_ps["ivb"], 1)
ff_ps["resid_ivb"] = ff_ps["ivb"] - (slope_ivb * ff_ps["rel_z"] + int_ivb)
slow_elite_ride = ff_ps[(ff_ps["v50"] < 143.5) & (ff_ps["resid_ivb"] >= 1.5)]
fast_dead_zone = ff_ps[(ff_ps["v50"] >= 146.0) & (ff_ps["resid_ivb"] <= -1.0)]
out["velocity_deadzone_reversal"] = {
    "n_total_ff_seasons": int(len(ff_ps)),
    "corr_v50_rv": round(float(stats.pearsonr(ff_ps["v50"], ff_ps["rv100"])[0]), 3),
    "corr_resid_ivb_rv": round(float(stats.pearsonr(ff_ps["resid_ivb"], ff_ps["rv100"])[0]), 3),
    "corr_resid_ivb_whiff": round(float(stats.pearsonr(ff_ps["resid_ivb"], ff_ps["whiff_pct"])[0]), 3),
    "slow_elite_ride": {
        "n": int(len(slow_elite_ride)), "avg_v50": round(float(slow_elite_ride["v50"].mean()), 2),
        "avg_ivb": round(float(slow_elite_ride["ivb"].mean()), 2), "avg_rv100": round(float(slow_elite_ride["rv100"].mean()), 3),
        "avg_whiff": round(float(slow_elite_ride["whiff_pct"].mean()), 1),
        "examples": slow_elite_ride.sort_values("rv100", ascending=False)["name"].head(5).tolist()
    },
    "fast_dead_zone": {
        "n": int(len(fast_dead_zone)), "avg_v50": round(float(fast_dead_zone["v50"].mean()), 2),
        "avg_ivb": round(float(fast_dead_zone["ivb"].mean()), 2), "avg_rv100": round(float(fast_dead_zone["rv100"].mean()), 3),
        "avg_whiff": round(float(fast_dead_zone["whiff_pct"].mean()), 1),
        "examples": fast_dead_zone.sort_values("rv100", ascending=True)["name"].head(5).tolist()
    }
}

# ==============================================================================
# 3. FOREIGN vs DOMESTIC DIVIDE (2023-2026 PITCHERS & HITTERS)
# ==============================================================================
psb = pd.read_csv(f"{STATIZ_DIR}/player_season_basic.csv")
psb["IP_dec"] = ip_to_dec(psb["IP"])
psb = psb[psb["year"].isin([2023, 2024, 2025, 2026])].copy()

# Detect Foreign/Non-Korean players cleanly via p_nameEN + Korean surname pattern!
kor_surnames = set("김이박최정강조윤장임한오서신권황안송류유전홍고문양손배백허남심노하곽성차주우구라민진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용")
def is_foreign(row):
    nm = str(row["p_name"]).strip()
    en = str(row["p_nameEN"]).strip() if pd.notna(row["p_nameEN"]) else ""
    # Exception: Asian quota Taiwanese/Japanese players in 2026 (왕옌청, 스기모토, 카네무라, etc.)
    if nm in {"왕옌청", "린위민", "구린루이양"}:
        return True
    # Check English name: Korean names in Statiz almost always have hyphenated first name "XX-YY Surname" or 2 words ending in Korean surname
    if en and "-" in en and len(en.split()) == 2 and len(nm) in (2, 3) and nm[0] in kor_surnames:
        return False
    # Check Korean name length > 3 or non-Korean surname / foreign transliteration
    if len(nm) >= 4:
        return True
    if en and len(en.split()) >= 3:
        return True
    if nm and nm[0] not in kor_surnames:
        return True
    # Common 2-3 char foreign names whose first char happens to be in kor_surnames (e.g., 고메즈, 강? no, 네일/올러/와이스/폰세/화이트/후라도/디아즈/오스틴/라일리/벤자민/아빌라/소크라테스)
    en_tokens = en.split()
    kor_en_surnames = {"Kim","Lee","Park","Choi","Jung","Jeong","Kang","Cho","Jo","Yoon","Yun","Jang","Lim","Im","Han","Oh","Seo","Suh","Shin","Kwon","Hwang","Ahn","An","Song","Ryu","Yoo","Yu","Jeon","Jun","Hong","Ko","Go","Moon","Mun","Yang","Son","Bae","Baek","Heo","Hur","Nam","Sim","Shim","Noh","Roh","Ha","Kwak","Gwak","Sung","Seong","Cha","Joo","Ju","Woo","Koo","Gu","Koo","Ra","Na","Min","Jin","Ji","Eom","Um","Chae","Won","Cheon","Chun","Bang","Kong","Gong","Hyun","Ham","Byun","Byeon","Yeom","Yeo","Choo","Chu","Do","So","Seok","Suk","Seon","Sun","Seol","Ma","Gil","Yeon","Wi","Pyo","Myung","Ki","Ban","Wang","Geum","Ok","Yuk","In","Maeng","Je","Mo","Tak","Kook","Eo","Eun","Pyeon","Yong","Goo","Ho","No","Yim","Ree","Yi","Cheong","Chong","Kwan","Hahn","Sohn","Pahk","Paik","Hwangbo","Namgoong","Jegal","Seonu","Sagong","Dokgo"}
    if en_tokens and en_tokens[-1] not in kor_en_surnames:
        return True
    return False

psb["is_foreign"] = psb.apply(is_foreign, axis=1)
# Spot check 2026 foreign detection accuracy!
f26_p = psb[(psb["year"]==2026) & (psb["IP_dec"]>=30) & (psb["is_foreign"])]["p_name"].unique().tolist()
d26_p = psb[(psb["year"]==2026) & (psb["IP_dec"]>=80) & (~psb["is_foreign"])]["p_name"].unique().tolist()
print(f"2026 Foreign Pitchers (>=30IP, n={len(f26_p)}):", f26_p[:25])
print(f"2026 Domestic Pitchers (>=80IP, n={len(d26_p)}):", d26_p[:20])

# Map foreign flag onto PBP by player_name (safe for foreign names)
foreign_names_all = set(psb[psb["is_foreign"]]["p_name"].dropna().unique())
pbp["p_is_foreign"] = pbp["pitcher_name"].isin(foreign_names_all)
pbp["b_is_foreign"] = pbp["batter_name"].isin(foreign_names_all)
pa["p_is_foreign"] = pa["pitcher_name"].isin(foreign_names_all)
pa["b_is_foreign"] = pa["batter_name"].isin(foreign_names_all)

for_pit = {}
for y in [2023, 2024, 2025, 2026]:
    pt = psb[(psb["year"] == y) & (psb["IP_dec"] > 0)]
    sp = pt[pt["GS"] >= 5]
    gp_y = pbp[(pbp["season"] == y) & (pbp["pitch_number"] > 0)]
    for_pit[str(y)] = {}
    for lbl, flag in [("Foreign", True), ("Domestic", False)]:
        g = pt[pt["is_foreign"] == flag]
        gs = sp[sp["is_foreign"] == flag]
        tr = gp_y[gp_y["p_is_foreign"] == flag]
        ff = tr[tr["pitch_type"] == "FF"]
        for_pit[str(y)][lbl] = {
            "total_ip_share_pct": round(float(g["IP_dec"].sum() / pt["IP_dec"].sum() * 100), 1),
            "sp_ip_share_pct": round(float(gs["IP_dec"].sum() / sp["IP_dec"].sum() * 100), 1),
            "war_share_pct": round(float(g["WAR"].sum() / max(pt["WAR"].sum(), 1) * 100), 1),
            "era": round(float(g["ER"].sum() * 9.0 / g["IP_dec"].sum()), 2),
            "sp_era": round(float(gs["ER"].sum() * 9.0 / max(gs["IP_dec"].sum(), 1)), 2),
            "k_pct": round(float(g["SO"].sum() / g["TBF"].sum() * 100), 1),
            "bb_pct": round(float(g["BB"].sum() / g["TBF"].sum() * 100), 1),
            "ff_v50": round(float(ff["v50_kmh"].mean()), 2),
            "st_pct": round(float((tr["pitch_type"] == "ST").mean() * 100), 2),
            "fc_pct": round(float((tr["pitch_type"] == "FC").mean() * 100), 2),
            "si_pct": round(float((tr["pitch_type"] == "SI").mean() * 100), 2),
            "whiff_pct": round(float(tr["is_whiff"].sum() / max(tr["is_swing"].sum(), 1) * 100), 1),
        }
out["foreign_vs_domestic_pitchers"] = for_pit

for_bat = {}
for y in [2023, 2024, 2025, 2026]:
    bt = psb[(psb["year"] == y) & (psb["PA"] > 0) & (psb["IP_dec"].isna() | (psb["IP_dec"] == 0))]
    gp_y = pbp[(pbp["season"] == y) & (pbp["pitch_number"] > 0)]
    for_bat[str(y)] = {}
    for lbl, flag in [("Foreign", True), ("Domestic", False)]:
        g = bt[bt["is_foreign"] == flag]
        tr = gp_y[gp_y["b_is_foreign"] == flag]
        ab = g["AB"].sum()
        obp = (g["H"].sum()+g["BB"].sum()+g["HP"].fillna(0).sum()) / max(ab+g["BB"].sum()+g["HP"].fillna(0).sum()+g["SF"].fillna(0).sum(), 1)
        slg = g["TB"].sum() / max(ab, 1)
        avg = g["H"].sum() / max(ab, 1)
        for_bat[str(y)][lbl] = {
            "pa_share_pct": round(float(g["PA"].sum() / bt["PA"].sum() * 100), 1),
            "hr_share_pct": round(float(g["HR"].sum() / bt["HR"].sum() * 100), 1),
            "war_share_pct": round(float(g["WAR"].sum() / max(bt["WAR"].sum(), 1) * 100), 1),
            "ops": round(float(obp + slg), 3), "iso": round(float(slg - avg), 3),
            "bb_pct": round(float(g["BB"].sum() / g["PA"].sum() * 100), 1),
            "k_pct": round(float(g["SO"].sum() / g["PA"].sum() * 100), 1),
            "chase_pct": round(float(tr.loc[~tr["in_abs_zone"], "is_swing"].mean() * 100), 1),
            "whiff_pct": round(float(tr["is_whiff"].sum() / max(tr["is_swing"].sum(), 1) * 100), 1),
        }
out["foreign_vs_domestic_batters"] = for_bat

# ==============================================================================
# 4. K-MEANS ARCHETYPE CLUSTERING (PITCHERS >=500p & HITTERS >=250 PA, 2023-2026)
# ==============================================================================
p_rows = []
for (y, pid), g in pbp[pbp["pitch_number"] > 0].groupby(["season", "pitcher"]):
    if len(g) < 500: continue
    gp = pa[(pa["season"] == y) & (pa["pitcher"] == pid)]
    ff = g[g["pitch_type"] == "FF"]
    p_rows.append({
        "season": y, "pitcher": pid, "name": g["pitcher_name"].iloc[0],
        "v50": ff["v50_kmh"].mean() if len(ff) >= 30 else g["v50_kmh"].quantile(0.8),
        "rel_z": g["release_pos_z"].median(),
        "ff_pct": (g["pitch_type"] == "FF").mean() * 100,
        "sifc_pct": g["pitch_type"].isin(["SI", "FC"]).mean() * 100,
        "slst_pct": g["pitch_type"].isin(["SL", "ST"]).mean() * 100,
        "foch_pct": g["pitch_type"].isin(["FO", "CH"]).mean() * 100,
        "cu_pct": (g["pitch_type"] == "CU").mean() * 100,
        "whiff_pct": g["is_whiff"].sum() / max(g["is_swing"].sum(), 1) * 100,
        "zone_pct": g["in_abs_zone"].mean() * 100,
        "woba": gp["woba_num"].sum() / max(gp["woba_den"].sum(), 1),
        "k_pct": gp["is_so"].mean() * 100, "bb_pct": gp["is_bb"].mean() * 100,
        "re_100pa": -gp["pa_delta_re"].mean() * 100,
    })
pdf = pd.DataFrame(p_rows).dropna()
p_feats = ["v50", "rel_z", "ff_pct", "sifc_pct", "slst_pct", "foch_pct", "cu_pct"]
Xp = StandardScaler().fit_transform(pdf[p_feats])
pdf["cluster"] = KMeans(n_clusters=5, random_state=42, n_init=20).fit_predict(Xp)
p_arch = {}
for c, g in pdf.groupby("cluster"):
    p_arch[f"Cluster_{c}"] = {
        "n": int(len(g)),
        "share_2023": round(float((g["season"]==2023).sum() / (pdf["season"]==2023).sum() * 100), 1),
        "share_2026": round(float((g["season"]==2026).sum() / (pdf["season"]==2026).sum() * 100), 1),
        "v50": round(float(g["v50"].mean()), 1), "rel_z": round(float(g["rel_z"].mean()), 2),
        "ff": round(float(g["ff_pct"].mean()), 1), "sifc": round(float(g["sifc_pct"].mean()), 1),
        "slst": round(float(g["slst_pct"].mean()), 1), "foch": round(float(g["foch_pct"].mean()), 1),
        "cu": round(float(g["cu_pct"].mean()), 1),
        "woba": round(float(g["woba"].mean()), 3), "k_pct": round(float(g["k_pct"].mean()), 1),
        "bb_pct": round(float(g["bb_pct"].mean()), 1), "re_100pa": round(float(g["re_100pa"].mean()), 2),
        "examples_2026": g[g["season"]==2026].sort_values("re_100pa", ascending=False)["name"].head(4).tolist()
    }
out["pitcher_archetypes"] = p_arch

# Hitter Archetypes (>=250 PA in 2023-2026)
b_rows = []
for (y, bid), g in pbp[pbp["pitch_number"] > 0].groupby(["season", "batter"]):
    gp = pa[(pa["season"] == y) & (pa["batter"] == bid)]
    if len(gp) < 250: continue
    ab = gp["is_ab"].sum()
    avg = gp["is_hit"].sum() / max(ab, 1)
    slg = gp["tb"].sum() / max(ab, 1)
    b_rows.append({
        "season": y, "batter": bid, "name": g["batter_name"].iloc[0],
        "iso": slg - avg, "k_pct": gp["is_so"].mean()*100, "bb_pct": gp["is_bb"].mean()*100,
        "chase_pct": g.loc[~g["in_abs_zone"], "is_swing"].mean()*100,
        "z_swing_pct": g.loc[g["in_abs_zone"], "is_swing"].mean()*100,
        "whiff_pct": g["is_whiff"].sum()/max(g["is_swing"].sum(), 1)*100,
        "woba": gp["woba_num"].sum()/max(gp["woba_den"].sum(), 1),
        "hr_pct": gp["is_hr"].mean()*100,
    })
bdf = pd.DataFrame(b_rows).dropna()
b_feats = ["iso", "bb_pct", "k_pct", "chase_pct", "z_swing_pct", "whiff_pct"]
Xb = StandardScaler().fit_transform(bdf[b_feats])
bdf["cluster"] = KMeans(n_clusters=4, random_state=42, n_init=20).fit_predict(Xb)
b_arch = {}
for c, g in bdf.groupby("cluster"):
    b_arch[f"Cluster_{c}"] = {
        "n": int(len(g)),
        "share_2023": round(float((g["season"]==2023).sum() / (bdf["season"]==2023).sum() * 100), 1),
        "share_2026": round(float((g["season"]==2026).sum() / (bdf["season"]==2026).sum() * 100), 1),
        "woba": round(float(g["woba"].mean()), 3), "iso": round(float(g["iso"].mean()), 3),
        "bb_pct": round(float(g["bb_pct"].mean()), 1), "k_pct": round(float(g["k_pct"].mean()), 1),
        "chase_pct": round(float(g["chase_pct"].mean()), 1), "z_swing_pct": round(float(g["z_swing_pct"].mean()), 1),
        "whiff_pct": round(float(g["whiff_pct"].mean()), 1),
        "examples_2026": g[g["season"]==2026].sort_values("woba", ascending=False)["name"].head(4).tolist()
    }
out["hitter_archetypes"] = b_arch

# ==============================================================================
# 5. COUNT-SPECIFIC OPTIMAL PITCH SELECTION & LATE HIGH-LEVERAGE (7-9회 ≤2점차)
# ==============================================================================
d26 = pbp[(pbp["season"] == 2026) & (pbp["pitch_number"] > 0)].copy()
behind = d26[d26["balls"] > d26["strikes"]]
two_s = d26[d26["strikes"] == 2]
out["count_optimal_pitch_2026"] = {
    "behind_counts": {pt: {"n": int(len(g)), "usage_pct": round(len(g)/len(behind)*100, 1),
                           "rv100": round(float(g["pit_rv"].mean()*100), 3),
                           "zone_pct": round(float(g["in_abs_zone"].mean()*100), 1)}
                      for pt, g in behind.groupby("pitch_type") if len(g) >= 500},
    "two_strike_kill": {pt: {"n": int(len(g)), "usage_pct": round(len(g)/len(two_s)*100, 1),
                             "rv100": round(float(g["pit_rv"].mean()*100), 3),
                             "whiff_pct": round(float(g["is_whiff"].sum()/max(g["is_swing"].sum(),1)*100), 1),
                             "chase_pct": round(float(g.loc[~g["in_abs_zone"], "is_swing"].mean()*100), 1)}
                        for pt, g in two_s.groupby("pitch_type") if len(g) >= 500}
}

# High-leverage (inning >= 7 & |home_score - away_score| <= 2) vs Early/Normal (2026)
d26["is_hl"] = (d26["inning"] >= 7) & ((d26["home_score"] - d26["away_score"]).abs() <= 2)
pa26 = pa[pa["season"] == 2026].copy()
pa26["is_hl"] = (pa26["inning"] >= 7) & ((pa26["home_score"] - pa26["away_score"]).abs() <= 2)
out["high_leverage_2026"] = {
    lbl: {
        "pitches": int(len(gp)), "ff_v50": round(float(gp.loc[gp["pitch_type"]=="FF", "v50_kmh"].mean()), 2),
        "ff_pct": round(float((gp["pitch_type"]=="FF").mean()*100), 1),
        "st_pct": round(float((gp["pitch_type"]=="ST").mean()*100), 1),
        "fo_pct": round(float((gp["pitch_type"]=="FO").mean()*100), 1),
        "whiff_pct": round(float(gp["is_whiff"].sum()/max(gp["is_swing"].sum(),1)*100), 1),
        "woba": round(float(gpa["woba_num"].sum()/max(gpa["woba_den"].sum(),1)), 3),
        "k_pct": round(float(gpa["is_so"].mean()*100), 1), "bb_pct": round(float(gpa["is_bb"].mean()*100), 1),
    } for lbl, fl in [("High-Leverage (7-9회 ≤2점차)", True), ("Normal/Other", False)]
    for gp, gpa in [(d26[d26["is_hl"]==fl], pa26[pa26["is_hl"]==fl])]
}

# ==============================================================================
# 6. INNING ARCHITECTURE & CLOSER DECENTRALIZATION (2023-2026)
# ==============================================================================
in_arch = {}
for y in [2023, 2024, 2025, 2026]:
    pt = psb[(psb["year"] == y) & (psb["IP_dec"] > 0)]
    sp = pt[pt["GS"] >= 5]
    # Starter IP per GS
    sp_ip_gs = sp["IP_dec"].sum() / max(sp["GS"].sum(), 1)
    # Closer concentration per team
    cl_conc, n_sv_p = [], []
    for tc, g in pt.groupby("t_code"):
        tot_s = g["S"].fillna(0).sum()
        if tot_s > 0:
            cl_conc.append(g["S"].fillna(0).max() / tot_s * 100)
            n_sv_p.append((g["S"].fillna(0) >= 1).sum())
    cl15 = pt[pt["S"].fillna(0) >= 15]
    # Bullpen share (GS == 0)
    pure_rp = pt[pt["GS"].fillna(0) == 0]
    in_arch[str(y)] = {
        "sp_ip_per_gs": round(float(sp_ip_gs), 2),
        "pure_rp_ip_share_pct": round(float(pure_rp["IP_dec"].sum() / pt["IP_dec"].sum() * 100), 1),
        "top_closer_save_share_pct": round(float(np.mean(cl_conc)), 1),
        "avg_pitchers_with_save_per_team": round(float(np.mean(n_sv_p)), 2),
        "closer_ip_per_g": round(float(cl15["IP_dec"].sum() / max(cl15["G"].sum(), 1)), 3),
        "sp_150_plus": int((pt[pt["GS"]>=15].groupby("p_no")["IP_dec"].sum() >= 150).sum()),
        "sp_170_plus": int((pt[pt["GS"]>=15].groupby("p_no")["IP_dec"].sum() >= 170).sum()),
    }
out["inning_architecture_2023_2026"] = in_arch

# ==============================================================================
# 7. FIRST-PITCH HUNTING (0-0) & KBO SACRIFICE BUNT EMPIRICAL RE24 ROI
# ==============================================================================
fp26 = d26[(d26["balls"] == 0) & (d26["strikes"] == 0)].merge(
    pa26[["game_pk", "at_bat_number", "woba_num", "woba_den", "is_so", "is_bb", "is_hr", "is_hit", "is_ab", "tb"]],
    on=["game_pk", "at_bat_number"], how="inner"
)
fp_tbl = {}
for lbl, m in [
    ("0-0 In-Zone Swing", fp26["in_abs_zone"] & fp26["is_swing"]),
    ("0-0 In-Zone Take (0-1)", fp26["in_abs_zone"] & (~fp26["is_swing"])),
    ("0-0 Out-of-Zone Swing (Chase)", (~fp26["in_abs_zone"]) & fp26["is_swing"]),
    ("0-0 Out-of-Zone Take (1-0)", (~fp26["in_abs_zone"]) & (~fp26["is_swing"])),
    ("0-0 All Swing", fp26["is_swing"]),
    ("0-0 All Take", ~fp26["is_swing"]),
]:
    g = fp26[m]
    fp_tbl[lbl] = {
        "pa": int(len(g)), "woba": round(float(g["woba_num"].sum()/max(g["woba_den"].sum(),1)), 3),
        "ba": round(float(g["is_hit"].sum()/max(g["is_ab"].sum(),1)), 3),
        "slg": round(float(g["tb"].sum()/max(g["is_ab"].sum(),1)), 3),
        "hr_pct": round(float(g["is_hr"].mean()*100), 2),
        "k_pct": round(float(g["is_so"].mean()*100), 1), "bb_pct": round(float(g["is_bb"].mean()*100), 1),
    }
out["first_pitch_hunting_2026"] = fp_tbl

# Empirical 2023-2026 KBO RE24 & P(R>=1) Matrix (24 states) & Sacrifice Bunt ROI!
re_all = pa.groupby(["outs_when_up", "base_state"]).agg(
    n=("runs_rest_of_inning", "count"),
    re24=("runs_rest_of_inning", "mean"),
    prob_score=("scored_rest", "mean")
).reset_index()
base_lbl = {0:"Empty", 1:"1B", 2:"2B", 3:"1B+2B", 4:"3B", 5:"1B+3B", 6:"2B+3B", 7:"Loaded"}
re_mat = {}
for _, r in re_all.iterrows():
    re_mat[f"{int(r['outs_when_up'])}Out_{base_lbl[int(r['base_state'])]}"] = {
        "n": int(r["n"]), "re24": round(float(r["re24"]), 3), "prob_score_pct": round(float(r["prob_score"]*100), 1)
    }
out["kbo_re24_matrix_2023_2026"] = re_mat

# Exact Bunt Economics
b0_1 = re_mat["0Out_1B"]
b1_2 = re_mat["1Out_2B"]
b0_12 = re_mat["0Out_1B+2B"]
b1_23 = re_mat["1Out_2B+3B"]
# Also empirical actual PA delta_re of sac_bunt in 0Out_1B and 0Out_1B+2B
sb_01 = pa[(pa["outs_when_up"]==0) & (pa["base_state"]==1) & (pa["is_sac_bunt"]==1)]
sb_012 = pa[(pa["outs_when_up"]==0) & (pa["base_state"]==3) & (pa["is_sac_bunt"]==1)]
out["bunt_roi_kbo"] = {
    "0Out_1B_to_1Out_2B": {
        "before_re24": b0_1["re24"], "after_re24": b1_2["re24"], "delta_re24": round(b1_2["re24"] - b0_1["re24"], 3),
        "before_prob": b0_1["prob_score_pct"], "after_prob": b1_2["prob_score_pct"], "delta_prob": round(b1_2["prob_score_pct"] - b0_1["prob_score_pct"], 1),
        "n_sac_bunts_4yr": int(len(sb_01))
    },
    "0Out_1B2B_to_1Out_2B3B": {
        "before_re24": b0_12["re24"], "after_re24": b1_23["re24"], "delta_re24": round(b1_23["re24"] - b0_12["re24"], 3),
        "before_prob": b0_12["prob_score_pct"], "after_prob": b1_23["prob_score_pct"], "delta_prob": round(b1_23["prob_score_pct"] - b0_12["prob_score_pct"], 1),
        "n_sac_bunts_4yr": int(len(sb_012))
    }
}

# ==============================================================================
# 8. POSITIONAL VALUE HIERARCHY (C..DH, 2023-2026)
# ==============================================================================
pos_map = {2:"C", 3:"1B", 4:"2B", 5:"3B", 6:"SS", 7:"LF", 8:"CF", 9:"RF", 10:"DH"}
bt_all = psb[(psb["PA"] > 0) & (psb["IP_dec"].isna() | (psb["IP_dec"] == 0))].copy()
bt_all["pos"] = bt_all["p_position"].map(pos_map)
pos_tbl = {}
for pos in ["C", "1B", "2B", "3B", "SS", "LF", "CF", "RF", "DH"]:
    g = bt_all[bt_all["pos"] == pos]
    g26 = g[g["year"] == 2026]
    ab = g["AB"].sum()
    obp = (g["H"].sum()+g["BB"].sum()+g["HP"].fillna(0).sum()) / max(ab+g["BB"].sum()+g["HP"].fillna(0).sum()+g["SF"].fillna(0).sum(), 1)
    slg = g["TB"].sum() / max(ab, 1)
    avg = g["H"].sum() / max(ab, 1)
    ab26 = g26["AB"].sum()
    ops26 = (g26["H"].sum()+g26["BB"].sum()+g26["HP"].fillna(0).sum())/max(ab26+g26["BB"].sum()+g26["HP"].fillna(0).sum()+g26["SF"].fillna(0).sum(),1) + g26["TB"].sum()/max(ab26,1)
    pos_tbl[pos] = {
        "pa_4yr": int(g["PA"].sum()), "avg": round(float(avg), 3), "obp": round(float(obp), 3),
        "slg": round(float(slg), 3), "ops_4yr": round(float(obp + slg), 3), "ops_2026": round(float(ops26), 3),
        "iso": round(float(slg - avg), 3), "hr_per_600pa": round(float(g["HR"].sum()/g["PA"].sum()*600), 1),
        "war_per_600pa": round(float(g["WAR"].sum()/g["PA"].sum()*600), 2),
        "def_war_per_600pa": round(float(g["WARDef"].fillna(0).sum()/g["PA"].sum()*600), 2),
    }
out["positional_hierarchy_2023_2026"] = pos_tbl

# ==============================================================================
# 9. ALL 9 KBO STADIUMS MULTI-YEAR PARK FACTORS & LHB/RHB ASYMMETRY (2023-2026)
# ==============================================================================
# Split Daejeon into Old (2023-2024) vs New Ballpark (2025-2026)! Combine LG+OB = 잠실!
stadium_map = {
    "LG": "잠실 (LG·두산)", "OB": "잠실 (LG·두산)", "WO": "고척 (키움)", "SK": "문학 (SSG)",
    "KT": "수원 (KT)", "SS": "대구 라팍 (삼성)", "LT": "사직 (롯데)", "NC": "창원 (NC)", "HT": "광주 (KIA)"
}
pa_st = pa.copy()
pa_st["stadium"] = np.where((pa_st["home_team"]=="HH") & (pa_st["season"]<=2024), "대전 구구장 (23-24)",
                   np.where((pa_st["home_team"]=="HH") & (pa_st["season"]>=2025), "대전 신구장 (25-26)",
                            pa_st["home_team"].map(stadium_map)))
# Compute team-adjusted multi-year PF per home_team (split HH 23-24 vs 25-26)
pa_st["team_era"] = np.where((pa_st["home_team"]=="HH") & (pa_st["season"]<=2024), "HH_old",
                    np.where((pa_st["home_team"]=="HH") & (pa_st["season"]>=2025), "HH_new", pa_st["home_team"]))
g_all = pa_st.groupby(["season", "game_pk", "home_team", "away_team", "stadium"]).agg(
    runs=("runs_scored", "sum"), hrs=("is_hr", "sum"), b2=("is_2b", "sum")
).reset_index()

st_pf = {}
for st_name in sorted(pa_st["stadium"].dropna().unique()):
    # Home games at this stadium
    hm_g = g_all[g_all["stadium"] == st_name]
    hm_teams = hm_g["home_team"].unique()
    hm_yrs = hm_g["season"].unique()
    # Away games of those exact home teams in those exact seasons
    aw_g = g_all[g_all["away_team"].isin(hm_teams) & g_all["season"].isin(hm_yrs) & (g_all["stadium"] != st_name)]
    # LHB vs RHB HR% at stadium vs league other parks in same years
    pa_hm = pa_st[pa_st["stadium"] == st_name]
    pa_oth = pa_st[(pa_st["stadium"] != st_name) & (pa_st["season"].isin(hm_yrs))]
    l_hr_pf = (pa_hm[pa_hm["stand"]=="L"]["is_hr"].mean() / max(pa_oth[pa_oth["stand"]=="L"]["is_hr"].mean(), 1e-6)) * 100
    r_hr_pf = (pa_hm[pa_hm["stand"]=="R"]["is_hr"].mean() / max(pa_oth[pa_oth["stand"]=="R"]["is_hr"].mean(), 1e-6)) * 100
    l_2b_pf = (pa_hm[pa_hm["stand"]=="L"]["is_2b"].mean() / max(pa_oth[pa_oth["stand"]=="L"]["is_2b"].mean(), 1e-6)) * 100
    st_pf[st_name] = {
        "games": int(len(hm_g)),
        "R_PF": round(float(hm_g["runs"].mean() / max(aw_g["runs"].mean(), 0.01) * 100), 1),
        "HR_PF": round(float(hm_g["hrs"].mean() / max(aw_g["hrs"].mean(), 0.01) * 100), 1),
        "2B_PF": round(float(hm_g["b2"].mean() / max(aw_g["b2"].mean(), 0.01) * 100), 1),
        "LHB_HR_idx": round(float(l_hr_pf), 1), "RHB_HR_idx": round(float(r_hr_pf), 1),
        "LHB_2B_idx": round(float(l_2b_pf), 1),
    }
out["all_stadiums_pf_2023_2026"] = st_pf

# ==============================================================================
# 10. KBO TEAM WINNING FORMULA (40 TEAM-SEASONS) + 1-RUN GAME LUCK + PYTHAGOREAN
# ==============================================================================
t_map = {1001:"SS", 2002:"HT", 3001:"LT", 5002:"LG", 6002:"OB", 7002:"HH", 9002:"SK", 10001:"WO", 11001:"NC", 12001:"KT"}
ts = []
for y in [2023, 2024, 2025, 2026]:
    for tc, code in t_map.items():
        pt = psb[(psb["year"]==y) & (psb["t_code"]==tc) & (psb["IP_dec"]>0)]
        bt = psb[(psb["year"]==y) & (psb["t_code"]==tc) & (psb["PA"]>0) & (psb["IP_dec"].isna() | (psb["IP_dec"]==0))]
        if len(pt) == 0: continue
        sp, rp = pt[pt["GS"]>=5], pt[pt["GS"]<5]
        ab = bt["AB"].sum()
        obp = (bt["H"].sum()+bt["BB"].sum()+bt["HP"].fillna(0).sum()) / (ab+bt["BB"].sum()+bt["HP"].fillna(0).sum()+bt["SF"].fillna(0).sum())
        slg = bt["TB"].sum() / ab
        f_war = pt[pt["is_foreign"]]["WAR"].sum() + bt[bt["is_foreign"]]["WAR"].sum()
        d_war = pt[~pt["is_foreign"]]["WAR"].sum() + bt[~bt["is_foreign"]]["WAR"].sum()
        # 1-run game record from gbi
        g_t = gbi[(gbi["year"]==y) & ((gbi["homeTeam"]==tc) | (gbi["awayTeam"]==tc))].copy()
        g_t["my_r"] = np.where(g_t["homeTeam"]==tc, g_t["homeScore"], g_t["awayScore"])
        g_t["op_r"] = np.where(g_t["homeTeam"]==tc, g_t["awayScore"], g_t["homeScore"])
        one_r = g_t[(g_t["my_r"] - g_t["op_r"]).abs() == 1]
        one_r_wpct = (one_r["my_r"] > one_r["op_r"]).mean() if len(one_r) >= 5 else np.nan
        # Top 4 SP IP count
        sp_140 = int((pt[pt["GS"]>=15].groupby("p_no")["IP_dec"].sum() >= 140).sum())
        w_cnt = int(pt["W"].fillna(0).sum())
        l_cnt = int(pt["L"].fillna(0).sum())
        r_for, r_ag = int(bt["R"].sum()), int(pt["R"].sum())
        pyth_wpct = (r_for**1.83) / (r_for**1.83 + r_ag**1.83)
        ts.append({
            "year": y, "team": code, "W": w_cnt, "L": l_cnt, "WPCT": w_cnt/max(w_cnt+l_cnt,1),
            "pyth_W": round(pyth_wpct * (w_cnt+l_cnt), 1),
            "R": r_for, "RA": r_ag, "R_diff": r_for - r_ag,
            "OPS": obp + slg, "OBP": obp, "SLG": slg,
            "SP_ERA": sp["ER"].sum()*9.0/sp["IP_dec"].sum(),
            "RP_ERA": rp["ER"].sum()*9.0/rp["IP_dec"].sum(),
            "SP_WAR": sp["WAR"].sum(), "RP_WAR": rp["WAR"].sum(),
            "PitWAR": pt["WAR"].sum(), "OffWAR": bt["WAROff"].sum(), "DefWAR": bt["WARDef"].sum(),
            "Foreign_WAR": f_war, "Domestic_WAR": d_war,
            "Free_Bases": pt["BB"].sum() + pt["HP"].fillna(0).sum() + pt["WP"].fillna(0).sum() + pt["BK"].fillna(0).sum(),
            "SB_pct": bt["SB"].fillna(0).sum() / max(bt["SB"].fillna(0).sum() + bt["CS"].fillna(0).sum(), 1) * 100,
            "one_run_wpct": one_r_wpct, "sp_140_cnt": sp_140,
        })
tsdf = pd.DataFrame(ts)
# 1-run game YoY correlation
ts_m = tsdf.merge(tsdf, left_on=["team", "year"], right_on=["team", tsdf["year"] - 1], suffixes=("_t", "_t1"))
s1r = ts_m[["one_run_wpct_t", "one_run_wpct_t1"]].dropna()
r_1r, p_1r = stats.pearsonr(s1r["one_run_wpct_t"], s1r["one_run_wpct_t1"])

# Playoff teams (top 5 each year) vs Bottom 5 comparison
tsdf["is_playoff"] = tsdf.groupby("year")["W"].rank(ascending=False) <= 5
po, npo = tsdf[tsdf["is_playoff"]], tsdf[~tsdf["is_playoff"]]

win_corrs = {}
for col in ["PitWAR", "OffWAR", "SP_ERA", "RP_ERA", "OPS", "OBP", "SLG", "Domestic_WAR", "Foreign_WAR", "DefWAR", "Free_Bases", "SB_pct", "one_run_wpct"]:
    s = tsdf[[col, "W"]].dropna()
    r, p = stats.pearsonr(s[col], s["W"])
    win_corrs[col] = {"r": round(float(r), 3), "p": round(float(p), 4),
                      "playoff_avg": round(float(po[col].mean()), 2), "non_playoff_avg": round(float(npo[col].mean()), 2)}

out["winning_formula_40_team_seasons"] = {
    "n": int(len(tsdf)),
    "pyth_r": round(float(stats.pearsonr(tsdf["pyth_W"], tsdf["W"])[0]), 3),
    "one_run_yoy_r": round(float(r_1r), 3), "one_run_yoy_p": round(float(p_1r), 4), "one_run_n": int(len(s1r)),
    "drivers": win_corrs
}

# Print comprehensive console digest!
print("\n=== 1. ABS GEOMETRY & BALL RESTITUTION & DURATION & TEMP ===")
print(pd.DataFrame(abs_geom).T.to_string())
print("Duration:", out["game_duration_yearly"])
print("Temperature:", out["temperature_scoring_effect"])
print("Monthly Curve:\n", pd.DataFrame(mo_curve).T.to_string())

print("\n=== 2. ARM-SLOT / SIDEARM SURVIVAL (2023->2026) & DEAD-ZONE REVERSAL ===")
for sl in ["Submarine/Sidearm (<5.0ft)", "Low-3/4 (5.0–5.6ft)", "Mid-3/4 (5.6–6.1ft)", "High Overhand (≥6.1ft)"]:
    row = [f"{sl:28s}:"]
    for y in ["2023", "2024", "2025", "2026"]:
        d = slot_yr[y][sl]
        row.append(f"{y}({d['share_pct']:4.1f}%, wOBA {d['woba']:.3f}, RV {d['rv100']:+.2f})")
    print(" | ".join(row))
print("Arm-Slot x Pitch-Type RV/100 (ABS 2024-2026):")
for sl, d in slot_pt.items():
    print(f"  {sl:28s}:", {k: v["rv100"] for k, v in d.items()})
print("Dead-Zone Reversal:", json.dumps(out["velocity_deadzone_reversal"], ensure_ascii=False))

print("\n=== 3. FOREIGN vs DOMESTIC (PITCHERS & BATTERS) ===")
print("Pitchers 2023 vs 2026:", json.dumps({"2023": for_pit["2023"], "2026": for_pit["2026"]}, indent=2))
print("Batters 2023 vs 2026:", json.dumps({"2023": for_bat["2023"], "2026": for_bat["2026"]}, indent=2))

print("\n=== 4. PITCHER & HITTER ARCHETYPES (K-MEANS) ===")
print(pd.DataFrame(p_arch).T.to_string())
print(pd.DataFrame(b_arch).T.to_string())

print("\n=== 5. COUNT-OPTIMAL PITCH & HIGH LEVERAGE ===")
print("Behind:", out["count_optimal_pitch_2026"]["behind_counts"])
print("2-Strike Kill:", out["count_optimal_pitch_2026"]["two_strike_kill"])
print("High-Leverage:", out["high_leverage_2026"])

print("\n=== 6. INNING ARCHITECTURE & CLOSERS ===")
print(pd.DataFrame(in_arch).T.to_string())

print("\n=== 7. FIRST-PITCH HUNTING & BUNT ROI ===")
print(pd.DataFrame(fp_tbl).T.to_string())
print("Bunt ROI:", out["bunt_roi_kbo"])

print("\n=== 8. POSITIONAL HIERARCHY ===")
print(pd.DataFrame(pos_tbl).T.to_string())

print("\n=== 9. ALL 9 STADIUMS PARK FACTORS (2023-2026) ===")
print(pd.DataFrame(st_pf).T.sort_values("R_PF", ascending=False).to_string())

print("\n=== 10. KBO TEAM WINNING FORMULA (40 TEAM-SEASONS) ===")
print(f"Pythagorean r={out['winning_formula_40_team_seasons']['pyth_r']}, 1-Run YoY r={r_1r:+.3f} (p={p_1r:.4f})")
print(pd.DataFrame(win_corrs).T.sort_values("r", key=lambda s: s.abs(), ascending=False).to_string())

with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("\nSAVED PURE KBO MASTER JSON TO", OUT_JSON)
