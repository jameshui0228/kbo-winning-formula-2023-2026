#!/usr/bin/env python3
"""
Generates 4 crisp, restrained editorial charts (SVG + 2x Retina PNG via Chrome+PyMuPDF)
for the ku-sda.com flagship KBO magazine feature:
"외국인이 아니라 토종 뎁스가 우승을 가른다: 40개 팀-시즌이 증명한 KBO 승리 방정식"
100% grounded in verified JSON data, Pretendard typography, zero AI-slop aesthetics.
"""
import json
import os
import pathlib
import subprocess
import html as html_lib
import fitz

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "outputs" / "data"
FONTS_DIR = pathlib.Path(os.environ.get("PRETENDARD_FONTS_DIR", str(ROOT / "assets" / "fonts")))
OUT_DIR = ROOT / "magazine"
CHART_DIR = OUT_DIR / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR = ROOT / ".tmp_chart_render"
TMP_DIR.mkdir(parents=True, exist_ok=True)

deep = json.loads((DATA_DIR / "ku_sda_winning_formula_deep.json").read_text())
d2 = json.loads((DATA_DIR / "pure_kbo_deep_trends.json").read_text())
ts = deep["team_seasons"]

# Editorial Magazine Palette (Warm Paper-White + Ink + Deep Navy + Muted Crimson + Cool Gray)
BG = "#FFFFFF"
INK = "#16181D"
MUTED = "#5A6270"
LIGHT = "#858E9B"
GRID = "#E6E9EF"
RULE = "#C5CCD6"
NAVY = "#1B3B6F"
NAVY_MID = "#486C9E"
NAVY_SOFT = "#BDCCE0"
CRIMSON = "#B03A2E"
CRIMSON_SOFT = "#E2ABA4"
STONE = "#8C96A5"
STONE_LIGHT = "#D5DBE3"
SUBTLE_BG = "#F6F8FB"

FONT = "Pretendard, sans-serif"


def esc(s):
    return html_lib.escape(str(s))


def render_svg_to_png(name: str, svg_str: str, w: int, h: int):
    # Save standalone SVG (with clean system fallback font stack + Pretendard)
    svg_path = CHART_DIR / f"{name}.svg"
    svg_path.write_text(svg_str, encoding="utf-8")

    # Render via Chrome headless with bundled static Pretendard TTFs -> PDF -> crisp 2.5x PNG
    html_doc = f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><style>
@font-face {{ font-family: 'Pretendard'; src: url('file://{FONTS_DIR}/Pretendard-Regular.ttf') format('truetype'); font-weight: 400; }}
@font-face {{ font-family: 'Pretendard'; src: url('file://{FONTS_DIR}/Pretendard-Medium.ttf') format('truetype'); font-weight: 500; }}
@font-face {{ font-family: 'Pretendard'; src: url('file://{FONTS_DIR}/Pretendard-SemiBold.ttf') format('truetype'); font-weight: 600; }}
@font-face {{ font-family: 'Pretendard'; src: url('file://{FONTS_DIR}/Pretendard-Bold.ttf') format('truetype'); font-weight: 700; }}
@page {{ size: {w}px {h}px; margin: 0; }}
html, body {{ margin: 0; padding: 0; width: {w}px; height: {h}px; background: #FFFFFF; font-family: 'Pretendard', sans-serif; overflow: hidden; }}
</style></head><body>{svg_str}</body></html>"""

    hp = TMP_DIR / f"{name}.html"
    pp = TMP_DIR / f"{name}.pdf"
    hp.write_text(html_doc, encoding="utf-8")

    subprocess.run([
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
        f"--print-to-pdf={pp}",
        f"file://{hp}",
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    doc = fitz.open(pp)
    mat = fitz.Matrix(2.2, 2.2)  # ~1800px crisp Retina PNG for web magazine
    pix = doc[0].get_pixmap(matrix=mat, alpha=False)
    png_path = CHART_DIR / f"{name}.png"
    pix.save(png_path)
    print(f"Rendered {name}: {pix.width}x{pix.height}px -> {png_path.name}")


def wrap_svg(w, h, title, subtitle, source, body):
    header = (
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="{BG}"/>'
        f'<line x1="28" y1="22" x2="{w-28}" y2="22" stroke="{INK}" stroke-width="1.6"/>'
        f'<text x="28" y="45" font-size="16" font-weight="700" fill="{INK}" letter-spacing="-0.3">{esc(title)}</text>'
        f'<text x="28" y="64" font-size="11.2" font-weight="400" fill="{MUTED}">{esc(subtitle)}</text>'
    )
    footer = (
        f'<line x1="28" y1="{h-30}" x2="{w-28}" y2="{h-30}" stroke="{GRID}" stroke-width="0.9"/>'
        f'<text x="28" y="{h-14}" font-size="9.2" fill="{LIGHT}">{esc(source)}</text>'
        f'<text x="{w-28}" y="{h-14}" text-anchor="end" font-size="9.2" font-weight="600" fill="{MUTED}">KU-SDA MAGAZINE</text>'
    )
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="display:block;font-family:{FONT};">{header}{body}{footer}</svg>'


# ==============================================================================
# CHART 1: Domestic WAR (R²=81.0%) vs Foreign/AQ WAR (R²=28.2%) Scatter
# ==============================================================================
def build_chart1():
    W, H = 860, 460
    out = []

    # Shared Y axis: Wins (42 .. 95)
    py, ph = 110, 278
    ymin, ymax = 42.0, 95.0
    def sy(v):
        return py + ph - (v - ymin) / (ymax - ymin) * ph

    # Legend at top
    out.append(f'<circle cx="34" cy="86" r="4.8" fill="{NAVY}"/><text x="45" y="90" font-size="10.2" fill="{MUTED}">가을야구 진출 (상위 5팀)</text>')
    out.append(f'<circle cx="185" cy="86" r="4.8" fill="{STONE}" fill-opacity="0.7"/><text x="196" y="90" font-size="10.2" fill="{MUTED}">포스트시즌 탈락 (하위 5팀)</text>')
    out.append(f'<circle cx="352" cy="86" r="5.5" fill="{CRIMSON}" stroke="#FFFFFF" stroke-width="1.2"/><text x="363" y="90" font-size="10.2" fill="{MUTED}">핵심 반례·주목 사례 (정규시즌 1위 = 4년 연속 토종 WAR 1위)</text>')

    # ---- LEFT PANEL: Domestic WAR -> Wins ----
    lx, lw = 64, 348
    lxmin, lxmax = -4.0, 54.0
    def lx_f(v):
        return lx + (v - lxmin) / (lxmax - lxmin) * lw

    out.append(f'<text x="{lx}" y="103" font-size="11.5" font-weight="700" fill="{NAVY}">A. 토종 선수단 WAR vs 정규시즌 승수</text>')
    out.append(f'<text x="{lx+lw}" y="103" text-anchor="end" font-size="10.5" font-weight="700" fill="{NAVY}">r = +0.900 · R² = 81.0%</text>')

    for tick in [50, 60, 70, 80, 90]:
        yy = sy(tick)
        out.append(f'<line x1="{lx}" y1="{yy:.1f}" x2="{lx+lw}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="0.9"/>')
        out.append(f'<text x="{lx-8}" y="{yy+3.5:.1f}" text-anchor="end" font-size="9.5" fill="{LIGHT}">{tick}승</text>')
    for tick in [0, 10, 20, 30, 40, 50]:
        xx = lx_f(tick)
        out.append(f'<line x1="{xx:.1f}" y1="{py}" x2="{xx:.1f}" y2="{py+ph}" stroke="{GRID}" stroke-width="0.8"/>')
        out.append(f'<text x="{xx:.1f}" y="{py+ph+16}" text-anchor="middle" font-size="9.5" fill="{LIGHT}">{tick}</text>')

    # Regression line: W = 45.376 + 0.901 * Dom_WAR
    x1, x2 = 0.0, 50.0
    out.append(f'<line x1="{lx_f(x1):.1f}" y1="{sy(45.376+0.901*x1):.1f}" x2="{lx_f(x2):.1f}" y2="{sy(45.376+0.901*x2):.1f}" stroke="{NAVY}" stroke-width="1.8" stroke-dasharray="5,3" opacity="0.75"/>')

    # Playoff cutoff line (72W approx)
    y72 = sy(72.5)
    out.append(f'<line x1="{lx}" y1="{y72:.1f}" x2="{lx+lw}" y2="{y72:.1f}" stroke="{RULE}" stroke-width="0.8" stroke-dasharray="2,2"/>')

    highlights_L = {
        (2025, "LG"): ("25 LG (1위·49.2)", 4, 16, "end"),
        (2026, "KT"): ("26 KT (1위·42.9)", -8, -7, "end"),
        (2024, "KIA"): ("24 KIA (1위·38.9)", -8, -7, "end"),
        (2023, "LG"): ("23 LG (1위·42.9)", -9, 3, "end"),
        (2025, "한화"): ("25 한화 (2위·33.2)", -8, -7, "end"),
        (2025, "키움"): ("25 키움 (10위·-1.0)", 8, -4, "start"),
        (2024, "키움"): ("24 키움 (10위·12.6)", 8, 4, "start"),
    }
    for r in ts:
        cx, cy = lx_f(r["Domestic_WAR"]), sy(r["W"])
        key = (r["year"], r["team"])
        is_hl = key in highlights_L
        col = CRIMSON if key in ((2025, "한화"), (2024, "키움"), (2025, "키움")) else (NAVY if r["is_po"] else STONE)
        rad = 5.4 if is_hl else 4.3
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad}" fill="{col}" fill-opacity="{0.95 if is_hl else 0.72}" stroke="#FFFFFF" stroke-width="1.0"/>')
    for r in ts:
        key = (r["year"], r["team"])
        if key in highlights_L:
            txt, dx, dy, anc = highlights_L[key]
            cx, cy = lx_f(r["Domestic_WAR"]), sy(r["W"])
            col = CRIMSON if key in ((2025, "한화"), (2024, "키움"), (2025, "키움")) else INK
            out.append(f'<text x="{cx+dx:.1f}" y="{cy+dy:.1f}" text-anchor="{anc}" font-size="9.0" font-weight="600" fill="{col}">{txt}</text>')

    out.append(f'<text x="{lx+lw/2:.1f}" y="{py+ph+34}" text-anchor="middle" font-size="10.0" font-weight="500" fill="{MUTED}">토종 선수단 합산 WAR (야수 + 투수)</text>')
    out.append(f'<rect x="{lx}" y="{py}" width="{lw}" height="{ph}" fill="none" stroke="{RULE}" stroke-width="1"/>')

    # ---- RIGHT PANEL: Foreign/AQ WAR -> Wins ----
    rx, rw = 472, 348
    rxmin, rxmax = 2.0, 20.5
    def rx_f(v):
        return rx + (v - rxmin) / (rxmax - rxmin) * rw

    out.append(f'<text x="{rx}" y="103" font-size="11.5" font-weight="700" fill="{MUTED}">B. 외국인·아시아쿼터 WAR vs 정규시즌 승수</text>')
    out.append(f'<text x="{rx+rw}" y="103" text-anchor="end" font-size="10.5" font-weight="700" fill="{CRIMSON}">r = +0.531 · R² = 28.2%</text>')

    for tick in [50, 60, 70, 80, 90]:
        yy = sy(tick)
        out.append(f'<line x1="{rx}" y1="{yy:.1f}" x2="{rx+rw}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="0.9"/>')
        out.append(f'<text x="{rx-8}" y="{yy+3.5:.1f}" text-anchor="end" font-size="9.5" fill="{LIGHT}">{tick}승</text>')
    for tick in [4, 8, 12, 16, 20]:
        xx = rx_f(tick)
        out.append(f'<line x1="{xx:.1f}" y1="{py}" x2="{xx:.1f}" y2="{py+ph}" stroke="{GRID}" stroke-width="0.8"/>')
        out.append(f'<text x="{xx:.1f}" y="{py+ph+16}" text-anchor="middle" font-size="9.5" fill="{LIGHT}">{tick}</text>')

    # Regression line: W = 52.146 + 1.612 * For_WAR
    fx1, fx2 = 4.0, 19.0
    out.append(f'<line x1="{rx_f(fx1):.1f}" y1="{sy(52.146+1.612*fx1):.1f}" x2="{rx_f(fx2):.1f}" y2="{sy(52.146+1.612*fx2):.1f}" stroke="{STONE}" stroke-width="1.6" stroke-dasharray="5,3" opacity="0.8"/>')
    out.append(f'<line x1="{rx}" y1="{y72:.1f}" x2="{rx+rw}" y2="{y72:.1f}" stroke="{RULE}" stroke-width="0.8" stroke-dasharray="2,2"/>')

    highlights_R = {
        (2025, "한화"): ("25 한화 (For 18.1 · 2위)", -8, -8, "end"),
        (2024, "롯데"): ("24 롯데 (For 15.3 · 7위)", 0, -10, "middle"),
        (2024, "키움"): ("24 키움 (For 13.5 · 10위)", 0, 15, "middle"),
        (2025, "KIA"): ("25 KIA (For 13.7 · 8위)", -9, 3, "end"),
        (2024, "두산"): ("24 두산 (For 8.2 · 4위)", -7, -8, "end"),
        (2025, "KT"): ("25 KT (For 5.8 · 공동5위)", 8, -6, "start"),
        (2024, "KIA"): ("24 KIA (For 11.2 · 1위)", -8, -7, "end"),
    }
    for r in ts:
        cx, cy = rx_f(r["Foreign_WAR"]), sy(r["W"])
        key = (r["year"], r["team"])
        is_hl = key in highlights_R
        col = CRIMSON if key in ((2024, "롯데"), (2024, "키움"), (2025, "KIA"), (2024, "두산")) else (NAVY if r["is_po"] else STONE)
        rad = 5.4 if is_hl else 4.3
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad}" fill="{col}" fill-opacity="{0.95 if is_hl else 0.72}" stroke="#FFFFFF" stroke-width="1.0"/>')
    for r in ts:
        key = (r["year"], r["team"])
        if key in highlights_R:
            txt, dx, dy, anc = highlights_R[key]
            cx, cy = rx_f(r["Foreign_WAR"]), sy(r["W"])
            col = CRIMSON if key in ((2024, "롯데"), (2024, "키움"), (2025, "KIA"), (2024, "두산")) else INK
            out.append(f'<text x="{cx+dx:.1f}" y="{cy+dy:.1f}" text-anchor="{anc}" font-size="9.0" font-weight="600" fill="{col}">{txt}</text>')

    out.append(f'<text x="{rx+rw/2:.1f}" y="{py+ph+34}" text-anchor="middle" font-size="10.0" font-weight="500" fill="{MUTED}">외국인·아시아쿼터 합산 WAR</text>')
    out.append(f'<rect x="{rx}" y="{py}" width="{rw}" height="{ph}" fill="none" stroke="{RULE}" stroke-width="1"/>')

    svg = wrap_svg(
        W, H,
        "토종 WAR은 승수의 81%를 설명하지만, 외국인 WAR은 28%에 그친다",
        "2023–2026 KBO 40개 팀-시즌의 토종 WAR(좌) 및 외국인·아시아쿼터 WAR(우)과 정규시즌 승수 관계",
        "자료: 스탯티즈 2023–2026 정규시즌 전수 (외국인·아시아쿼터 전수 분류 기준, 다중회귀 표준화 β: 토종 0.826 vs 외국인 0.167)",
        "".join(out),
    )
    render_svg_to_png("fig1_domestic_vs_foreign_scatter", svg, W, H)


# ==============================================================================
# CHART 2: 5-Way WAR Decomposition + Domestic Core vs Depth + Yearly Gap
# ==============================================================================
def build_chart2():
    W, H = 860, 440
    out = []

    # ---- LEFT PANEL: Inside Domestic & Foreign WAR (Correlation r & Playoff Gap) ----
    lx, ly, lw, lh = 178, 106, 232, 266
    out.append(f'<text x="28" y="94" font-size="11.5" font-weight="700" fill="{INK}">A. 6대 전력 세부 축의 승수 상관계수 (r) 및 상·하위권 격차</text>')

    bars = [
        ("토종 불펜 WAR", 0.789, "+4.47 WAR", NAVY, "표준화 β 1위 (0.473)"),
        ("토종 야수 뎁스 (6번+)", 0.715, "+3.71 WAR", NAVY, "PO +3.72 vs 하위 +0.01"),
        ("토종 선발 WAR", 0.570, "+2.80 WAR", NAVY_MID, "PO 8.30 vs 하위 5.50"),
        ("외국인 타자 WAR", 0.500, "+1.48 WAR", STONE, "PO 4.22 vs 하위 2.74"),
        ("토종 야수 주전 Top 5", 0.470, "+3.29 WAR", NAVY_SOFT, "스타보다 백업·하위층이 결정"),
        ("외국인 투수 WAR", 0.305, "+1.78 WAR", CRIMSON_SOFT, "p = 0.056 (유의 경계)"),
    ]
    xmax = 1.02
    for tick in [0.0, 0.2, 0.4, 0.6, 0.8]:
        xx = lx + tick / xmax * lw
        out.append(f'<line x1="{xx:.1f}" y1="{ly}" x2="{xx:.1f}" y2="{ly+lh}" stroke="{GRID}" stroke-width="0.9"/>')
        out.append(f'<text x="{xx:.1f}" y="{ly+lh+16}" text-anchor="middle" font-size="9.2" fill="{LIGHT}">{tick:.1f}</text>')

    rh = lh / len(bars)
    for i, (lab, rval, gap, col, sub) in enumerate(bars):
        cy = ly + (i + 0.5) * rh
        bw = rval / xmax * lw
        is_top = i in (0, 1)
        out.append(f'<text x="{lx-10}" y="{cy-1:.1f}" text-anchor="end" font-size="10.0" font-weight="{"700" if is_top else "500"}" fill="{INK}">{lab}</text>')
        out.append(f'<text x="{lx-10}" y="{cy+11:.1f}" text-anchor="end" font-size="8.2" fill="{LIGHT}">{sub}</text>')
        out.append(f'<rect x="{lx}" y="{cy-9:.1f}" width="{bw:.1f}" height="18" fill="{col}" rx="1.5"/>')
        out.append(f'<text x="{lx+bw+6:.1f}" y="{cy+3.5:.1f}" font-size="9.8" font-weight="700" fill="{NAVY if is_top else MUTED}">+{rval:.3f}</text>')
    out.append(f'<line x1="{lx}" y1="{ly}" x2="{lx}" y2="{ly+lh}" stroke="{INK}" stroke-width="1.0"/>')
    out.append(f'<text x="{lx+lw/2:.1f}" y="{ly+lh+33}" text-anchor="middle" font-size="9.5" fill="{MUTED}">정규시즌 승수와의 피어슨 상관계수 (r)</text>')

    # ---- RIGHT PANEL: Year-by-Year Playoff vs Non-Playoff WAR Gap (2023–2026) ----
    rx, ry, rw, rh = 496, 126, 330, 246
    out.append(f'<text x="466" y="94" font-size="11.5" font-weight="700" fill="{INK}">B. 연도별 가을야구 상위 5팀 vs 하위 5팀 WAR 격차</text>')
    out.append(f'<rect x="466" y="103" width="11" height="8" fill="{NAVY}"/><text x="481" y="111" font-size="9.3" fill="{MUTED}">토종 WAR 격차 (괄호=승수 r)</text>')
    out.append(f'<rect x="625" y="103" width="11" height="8" fill="{CRIMSON_SOFT}"/><text x="640" y="111" font-size="9.3" fill="{MUTED}">외국인·AQ WAR 격차</text>')

    yrs = ["2023", "2024", "2025", "2026 (AQ)"]
    dom_gaps = [9.8, 15.0, 16.8, 16.1]
    dom_rs = ["+.91", "+.83", "+.93", "+.94"]
    for_gaps = [4.1, -1.7, 6.3, 4.6]

    ymin, ymax = -4.0, 20.5
    def y_pos(v):
        return ry + rh - (v - ymin) / (ymax - ymin) * rh

    y0 = y_pos(0.0)
    for tick in [0, 5, 10, 15, 20]:
        yy = y_pos(tick)
        out.append(f'<line x1="{rx}" y1="{yy:.1f}" x2="{rx+rw}" y2="{yy:.1f}" stroke="{INK if tick==0 else GRID}" stroke-width="{1.0 if tick==0 else 0.85}"/>')
        out.append(f'<text x="{rx-8}" y="{yy+3.5:.1f}" text-anchor="end" font-size="9.2" fill="{LIGHT}">{tick:+d}</text>')

    xs = [rx + rw * (i + 0.5) / 4.0 for i in range(4)]
    bw = 26
    for i, x in enumerate(xs):
        dg = dom_gaps[i]
        fg = for_gaps[i]
        # Domestic bar
        yd = y_pos(dg)
        out.append(f'<rect x="{x-bw-2:.1f}" y="{yd:.1f}" width="{bw}" height="{y0-yd:.1f}" fill="{NAVY}" rx="1.5"/>')
        out.append(f'<text x="{x-bw/2-2:.1f}" y="{yd-14:.1f}" text-anchor="middle" font-size="9.4" font-weight="700" fill="{NAVY}">+{dg:.1f}</text>')
        out.append(f'<text x="{x-bw/2-2:.1f}" y="{yd-4:.1f}" text-anchor="middle" font-size="8.0" fill="{MUTED}">({dom_rs[i]})</text>')
        # Foreign bar
        if fg >= 0:
            yf = y_pos(fg)
            out.append(f'<rect x="{x+2:.1f}" y="{yf:.1f}" width="{bw}" height="{y0-yf:.1f}" fill="{CRIMSON_SOFT}" rx="1.5"/>')
            out.append(f'<text x="{x+bw/2+2:.1f}" y="{yf-5:.1f}" text-anchor="middle" font-size="9.0" font-weight="600" fill="{CRIMSON}">+{fg:.1f}</text>')
        else:
            yf = y_pos(fg)
            out.append(f'<rect x="{x+2:.1f}" y="{y0:.1f}" width="{bw}" height="{yf-y0:.1f}" fill="{CRIMSON}" rx="1.5"/>')
            out.append(f'<text x="{x+bw/2+2:.1f}" y="{yf+11:.1f}" text-anchor="middle" font-size="9.0" font-weight="700" fill="{CRIMSON}">{fg:.1f}</text>')
        out.append(f'<text x="{x:.1f}" y="{ry+rh+16:.1f}" text-anchor="middle" font-size="9.6" font-weight="600" fill="{INK}">{yrs[i]}</text>')

    out.append(f'<text x="{rx+rw/2:.1f}" y="{ry+rh+33}" text-anchor="middle" font-size="9.5" fill="{MUTED}">아시아쿼터(AQ) 도입 원년인 2026년에도 토종 격차는 +16.1 WAR 유지</text>')

    svg = wrap_svg(
        W, H,
        "‘주전 스타 5명’보다 ‘토종 불펜’과 ‘6번째 이후 야수 뎁스’가 순위를 가른다",
        "40개 팀-시즌 전력 세부 분해(좌) 및 2023–2026 연도별 가을야구 진출·탈락 팀 간 토종 vs 외국인 WAR 격차(우)",
        "자료: 스탯티즈 2023–2026 정규시즌 전수 (5변수 다중회귀 R² = 85.3%: 토종 불펜 β=0.473, 토종 야수 β=0.392, 토종 선발 β=0.202)",
        "".join(out),
    )
    render_svg_to_png("fig2_five_pillars_depth", svg, W, H)


# ==============================================================================
# CHART 3: Why Bullpen > Starter (Domestic IP Share) + Full Winning Equation
# ==============================================================================
def build_chart3():
    W, H = 860, 440
    out = []

    # ---- LEFT PANEL: Why Bullpen ERA (-0.64) beats SP ERA (-0.46) ----
    lx, ly, lw, lh = 56, 124, 324, 240
    out.append(f'<text x="28" y="94" font-size="11.5" font-weight="700" fill="{INK}">A. 왜 선발보다 불펜이 순위를 더 세게 가르나?</text>')
    out.append(f'<rect x="28" y="103" width="11" height="8" fill="{NAVY}"/><text x="43" y="111" font-size="9.2" fill="{MUTED}">토종 투수 소화 이닝 비중</text>')
    out.append(f'<rect x="172" y="103" width="11" height="8" fill="{STONE_LIGHT}"/><text x="187" y="111" font-size="9.2" fill="{MUTED}">외국인·아시아쿼터 이닝 비중</text>')

    # Two big horizontal 100% stacked bars (SP vs RP) + ERA SD & r comparison cards below
    # Bar 1: SP (58.5% Domestic / 41.5% Foreign; 2026: 55.1% / 44.9%)
    # Bar 2: RP (98.6% Domestic / 1.4% Foreign; 2026: 94.3% / 5.7%)
    groups = [
        ("선발 이닝 (4개년 평균)", 58.5, 41.5, "팀 간 SP ERA 표준편차 0.53 · 승수 상관 r = –0.46"),
        ("선발 이닝 (2026 AQ 원년)", 55.1, 44.9, "외국인+AQ가 선발 절반 가까이를 상향 평준화"),
        ("불펜 이닝 (4개년 평균)", 98.6, 1.4, "팀 간 RP ERA 표준편차 0.73 · 승수 상관 r = –0.64"),
        ("불펜 이닝 (2026 AQ 원년)", 94.3, 5.7, "불펜은 외국인이 메워줄 수 없는 순수 토종 영역"),
    ]
    row_h = lh / 4.0
    for i, (lab, dom_p, for_p, desc) in enumerate(groups):
        y0 = ly + i * row_h + 6
        is_rp = i >= 2
        out.append(f'<text x="{lx}" y="{y0+4:.1f}" font-size="9.6" font-weight="{"700" if is_rp else "600"}" fill="{NAVY if is_rp else INK}">{lab}</text>')
        wd = dom_p / 100.0 * lw
        wf = for_p / 100.0 * lw
        out.append(f'<rect x="{lx}" y="{y0+9:.1f}" width="{wd:.1f}" height="20" fill="{NAVY if is_rp else NAVY_MID}" rx="1.5"/>')
        out.append(f'<rect x="{lx+wd:.1f}" y="{y0+9:.1f}" width="{wf:.1f}" height="20" fill="{STONE_LIGHT}" rx="1.5"/>')
        out.append(f'<text x="{lx+wd/2:.1f}" y="{y0+22.5:.1f}" text-anchor="middle" font-size="9.6" font-weight="700" fill="#FFFFFF">토종 {dom_p:.1f}%</text>')
        if for_p >= 12:
            out.append(f'<text x="{lx+wd+wf/2:.1f}" y="{y0+22.5:.1f}" text-anchor="middle" font-size="9.0" font-weight="600" fill="{MUTED}">외국인 {for_p:.1f}%</text>')
        out.append(f'<text x="{lx}" y="{y0+41:.1f}" font-size="8.4" fill="{MUTED}">{desc}</text>')

    # ---- RIGHT PANEL: Complete KBO Winning Equation (10 Drivers |r|) ----
    rx, ry, rw, rh = 556, 108, 256, 266
    out.append(f'<text x="434" y="94" font-size="11.5" font-weight="700" fill="{INK}">B. 40개 팀-시즌 KBO 정규시즌 승수 결정 요인 (|r|)</text>')

    drivers = [
        ("토종 선수단 WAR", 0.900, "+0.90", NAVY, True),
        ("팀 투수 WAR (PitWAR)", 0.822, "+0.82", NAVY, False),
        ("팀 공격 WAR (OffWAR)", 0.718, "+0.72", NAVY_MID, False),
        ("팀 출루율 (OBP)", 0.675, "+0.68", NAVY_MID, True),
        ("불펜 평균자책점 (역)", 0.640, "–0.64", NAVY_MID, True),
        ("외국인·AQ WAR", 0.531, "+0.53", STONE, False),
        ("팀 수비 WAR (DefWAR)", 0.494, "+0.49", STONE, False),
        ("팀 장타율 (SLG)", 0.478, "+0.48", STONE, False),
        ("선발 평균자책점 (역)", 0.451, "–0.45", STONE_LIGHT, False),
        ("공짜 진루 억제 (역)", 0.401, "–0.40", STONE_LIGHT, False),
    ]
    xmax_r = 1.05
    for tick in [0.0, 0.25, 0.50, 0.75, 1.0]:
        xx = rx + tick / xmax_r * rw
        out.append(f'<line x1="{xx:.1f}" y1="{ry}" x2="{xx:.1f}" y2="{ry+rh}" stroke="{GRID}" stroke-width="0.85"/>')
        out.append(f'<text x="{xx:.1f}" y="{ry+rh+15}" text-anchor="middle" font-size="9.0" fill="{LIGHT}">{tick:.2f}</text>')

    drh = rh / len(drivers)
    for i, (lab, val, rstr, col, emph) in enumerate(drivers):
        cy = ry + (i + 0.5) * drh
        bw = val / xmax_r * rw
        out.append(f'<text x="{rx-8}" y="{cy+3.5:.1f}" text-anchor="end" font-size="9.3" font-weight="{"700" if emph else "400"}" fill="{INK}">{lab}</text>')
        out.append(f'<rect x="{rx}" y="{cy-6.5:.1f}" width="{bw:.1f}" height="13" fill="{col}" rx="1.2"/>')
        out.append(f'<text x="{rx+bw+5:.1f}" y="{cy+3.5:.1f}" font-size="9.2" font-weight="{"700" if emph else "500"}" fill="{NAVY if emph else MUTED}">{rstr}</text>')
    out.append(f'<line x1="{rx}" y1="{ry}" x2="{rx}" y2="{ry+rh}" stroke="{INK}" stroke-width="1.0"/>')
    out.append(f'<text x="{rx+rw/2:.1f}" y="{ry+rh+32}" text-anchor="middle" font-size="9.4" fill="{MUTED}">출루율(+0.68)이 장타율(+0.48)을, 불펜(–0.64)이 선발(–0.45)을 압도</text>')

    svg = wrap_svg(
        W, H,
        "선발은 외국인이 평준화한다 — 승부의 진짜 갈림길은 ‘98.6% 토종 불펜’과 ‘출루율’",
        "선발·불펜 이닝의 토종 점유율 비교(좌) 및 KBO 40개 팀-시즌 정규시즌 승수 핵심 설명변수 랭킹(우)",
        "자료: 스탯티즈 2023–2026 정규시즌 전수 (공짜 진루 = 볼넷+사구+폭투+보크 합계, 가을야구 634개 vs 하위권 688개)",
        "".join(out),
    )
    render_svg_to_png("fig3_bullpen_obp_mechanism", svg, W, H)


# ==============================================================================
# CHART 4: Myth-Buster — 1-Run Win% Flip-Flops & Signal vs Noise
# ==============================================================================
def build_chart4():
    W, H = 860, 440
    out = []

    # ---- LEFT PANEL: 1-Run Win% Slopegraph (Year t -> Year t+1 Flip-Flops) ----
    lx, ly, lw, lh = 76, 118, 286, 248
    out.append(f'<text x="28" y="94" font-size="11.5" font-weight="700" fill="{INK}">A. 1점 차 승률의 배신 (YoY r = –0.113, p = 0.55)</text>')
    out.append(f'<text x="28" y="108" font-size="9.3" fill="{MUTED}">전년도 ‘접전 강팀’은 이듬해 대부분 반대로 뒤집혔다</text>')

    ymin, ymax = 0.25, 0.72
    def sy(v):
        return ly + lh - (v - ymin) / (ymax - ymin) * lh

    for tick in [0.30, 0.40, 0.50, 0.60, 0.70]:
        yy = sy(tick)
        out.append(f'<line x1="{lx}" y1="{yy:.1f}" x2="{lx+lw}" y2="{yy:.1f}" stroke="{INK if tick==0.50 else GRID}" stroke-width="{0.9 if tick==0.50 else 0.8}" {"stroke-dasharray=\"4,3\"" if tick==0.50 else ""}/>')
        out.append(f'<text x="{lx-8}" y="{yy+3.5:.1f}" text-anchor="end" font-size="9.0" fill="{LIGHT}">.{int(round(tick*1000))}</text>')

    xL, xR = lx + 42, lx + lw - 42
    out.append(f'<line x1="{xL}" y1="{ly}" x2="{xL}" y2="{ly+lh}" stroke="{RULE}" stroke-width="0.9"/>')
    out.append(f'<line x1="{xR}" y1="{ly}" x2="{xR}" y2="{ly+lh}" stroke="{RULE}" stroke-width="0.9"/>')
    out.append(f'<text x="{xL}" y="{ly+lh+17}" text-anchor="middle" font-size="9.6" font-weight="600" fill="{INK}">Year t (직전 시즌)</text>')
    out.append(f'<text x="{xR}" y="{ly+lh+17}" text-anchor="middle" font-size="9.6" font-weight="600" fill="{INK}">Year t+1 (다음 시즌)</text>')

    # Verified top flip-flops from games_schedule.csv
    flips = [
        ("삼성 (25→26)", 0.346, 0.647, NAVY, -4, 6),
        ("한화 (25→26)", 0.571, 0.290, CRIMSON, 4, 4),
        ("KT (25→26)", 0.474, 0.667, NAVY_MID, 4, -6),
        ("KT (24→25)", 0.647, 0.474, CRIMSON_SOFT, -4, 4),
        ("키움 (24→25)", 0.400, 0.600, STONE, 4, 4),
    ]
    for lab, v0, v1, col, dy0, dy1 in flips:
        y0, y1 = sy(v0), sy(v1)
        is_main = col in (NAVY, CRIMSON)
        out.append(f'<line x1="{xL}" y1="{y0:.1f}" x2="{xR}" y2="{y1:.1f}" stroke="{col}" stroke-width="{2.5 if is_main else 1.5}" opacity="{0.95 if is_main else 0.72}"/>')
        out.append(f'<circle cx="{xL}" cy="{y0:.1f}" r="{4.2 if is_main else 3.2}" fill="{col}"/>')
        out.append(f'<circle cx="{xR}" cy="{y1:.1f}" r="{4.2 if is_main else 3.2}" fill="{col}"/>')
        # Labels left & right
        out.append(f'<text x="{xL-7}" y="{y0+dy0:.1f}" text-anchor="end" font-size="8.6" font-weight="{"700" if is_main else "500"}" fill="{col}">.{int(round(v0*1000))}</text>')
        out.append(f'<text x="{xR+7}" y="{y1+dy1:.1f}" text-anchor="start" font-size="8.7" font-weight="{"700" if is_main else "500"}" fill="{col}">.{int(round(v1*1000))} {lab}</text>')

    # ---- RIGHT PANEL: Signal vs Noise Reproducibility (YoY r) ----
    rx, ry, rw, rh = 564, 118, 256, 248
    out.append(f'<text x="454" y="94" font-size="11.5" font-weight="700" fill="{INK}">B. 연도 간 재현성 비교: 고유 스킬(Signal) vs 운(Noise)</text>')
    out.append(f'<text x="454" y="108" font-size="9.3" fill="{MUTED}">진짜 팀·개인 역량은 매년 반복되지만, 클러치·접전은 0으로 수렴</text>')

    sn = [
        ("투수 물리 구속 (v50)", 0.920, NAVY),
        ("타자 헛스윙률 (Whiff%)", 0.875, NAVY),
        ("타자 추격률 (Chase%)", 0.819, NAVY),
        ("투수 커맨드 (Location+)", 0.722, NAVY_MID),
        ("타자 순장타율 (ISO)", 0.720, NAVY_MID),
        ("투수 종합 (Pitching+)", 0.695, NAVY_MID),
        ("투수 표면 ERA", 0.135, STONE),
        ("투수 득점권 클러치 갭", 0.020, CRIMSON_SOFT),
        ("타자 득점권 클러치 갭", -0.009, CRIMSON_SOFT),
        ("팀 1점 차 경기 승률", -0.113, CRIMSON),
    ]
    xmin_s, xmax_s = -0.38, 1.08
    def sx_s(v):
        return rx + (v - xmin_s) / (xmax_s - xmin_s) * rw

    x0 = sx_s(0.0)
    for tick in [-0.2, 0.0, 0.2, 0.4, 0.6, 0.8, 1.0]:
        xx = sx_s(tick)
        out.append(f'<line x1="{xx:.1f}" y1="{ry}" x2="{xx:.1f}" y2="{ry+rh}" stroke="{INK if tick==0 else GRID}" stroke-width="{1.0 if tick==0 else 0.8}"/>')
        out.append(f'<text x="{xx:.1f}" y="{ry+rh+16}" text-anchor="middle" font-size="8.8" fill="{LIGHT}">{tick:+.1f}</text>')

    # Divider between signal & noise
    div_y = ry + rh * 0.60
    out.append(f'<line x1="454" y1="{div_y:.1f}" x2="{rx+rw}" y2="{div_y:.1f}" stroke="{RULE}" stroke-width="0.9" stroke-dasharray="3,2"/>')

    srh = rh / len(sn)
    for i, (lab, val, col) in enumerate(sn):
        cy = ry + (i + 0.5) * srh
        is_noise = i >= 6
        out.append(f'<text x="{rx-8}" y="{cy+3.5:.1f}" text-anchor="end" font-size="9.0" font-weight="{"700" if i in (0,9) else "500"}" fill="{CRIMSON if i==9 else INK}">{lab}</text>')
        if val >= 0:
            bx, bw = x0, sx_s(val) - x0
            tx, anc = sx_s(val) + 5, "start"
        else:
            bx, bw = sx_s(val), x0 - sx_s(val)
            tx, anc = sx_s(val) - 5, "end"
        out.append(f'<rect x="{bx:.1f}" y="{cy-5.8:.1f}" width="{max(2.0, bw):.1f}" height="11.6" fill="{col}" rx="1.2"/>')
        out.append(f'<text x="{tx:.1f}" y="{cy+3.5:.1f}" text-anchor="{anc}" font-size="8.8" font-weight="700" fill="{col if is_noise else NAVY}">{val:+.3f}</text>')

    out.append(f'<text x="{rx+rw/2:.1f}" y="{ry+rh+33}" text-anchor="middle" font-size="9.3" fill="{MUTED}">연도 간 상관계수 (YoY r · 0에 가까울수록 순수 운)</text>')

    svg = wrap_svg(
        W, H,
        "‘클러치 DNA’도 ‘접전 DNA’도 없었다 — 4년 전수 데이터가 지운 KBO 야구 통념",
        "1점 차 경기 승률의 연도 간 급반전 사례(좌) 및 주요 개인·팀 지표의 연도 간 재현성 비교(우)",
        "자료: KBO 2023–2026 정규시즌 2,866경기 박스스코어 및 882,837구 전수 (도루 성공률 SB%와 승수의 상관 r = –0.420)",
        "".join(out),
    )
    render_svg_to_png("fig4_myth_busters_1run", svg, W, H)


if __name__ == "__main__":
    build_chart1()
    build_chart2()
    build_chart3()
    build_chart4()
    print("ALL 4 KU-SDA MAGAZINE CHARTS GENERATED!")
