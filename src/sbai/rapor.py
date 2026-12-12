"""SPEC §13 — Turkish report: outputs/rapor.html (self-contained), outputs/rapor.md, outputs/figures/*.png and
outputs/calistirma_ozeti.json. Every number shown is read from the pipeline's output files (nothing is invented).
"""

from __future__ import annotations

import base64
import calendar
import html
import io
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter, MaxNLocator  # noqa: E402

from sbai.ayarlar import Settings  # noqa: E402
from sbai.maliyet_hesabi import TOTAL, load_unit_costs  # noqa: E402
from sbai.butce_ihtiyaci import load_official_budgets  # noqa: E402
from sbai.yardimci import (SbaiError, config_files, file_hashes, forecast_files, log, month_add,  # noqa: E402
                           parse_month, read_forecasts, utc_now_iso, verify_inputs, write_json, write_step_meta,
                           write_text)

# ---------------------------------------------------------------------------
# Vocabulary and formatting (Turkish)
# ---------------------------------------------------------------------------

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
AY_KISA = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
KATEGORI = {"personnel": "Personel", "tank": "Tanklar", "afv": "Zırhlı muharebe araçları", "artillery": "Topçu",
            "mrl": "Çok namlulu roketatarlar", "air_defense": "Hava savunma sistemleri", "aircraft": "Uçaklar",
            "helicopter": "Helikopterler", "uav": "İHA'lar", "cruise_missile": "Seyir füzeleri",
            "naval": "Deniz unsurları", "vehicles": "Araçlar ve yakıt tankerleri", "special": "Özel teçhizat",
            "ugv": "İnsansız kara araçları"}
GRUP = {"gs_RU": "GS – RU (iddia)", "oryx_UA": "Oryx – UA"}   # rev. 9: düşman yalnızca GS, kendi taraf yalnızca Oryx
KAYNAK = {"gs": "GS", "oryx": "Oryx"}
MODEL_TR = {"naive": "naive (son değer)", "ma3": "ma3 (3 aylık ortalama)", "snaive12": "snaive12 (12 ay önceki)",
            "ets": "ets (sönümlü trend)", "lgbm": "lgbm (LightGBM)", "ens": "ens (ets+lgbm+ma3 ort.)",
            "ma3_fallback": "ma3_fallback"}

# chart system (dataviz reference palette, light mode; fixed slot order, never cycled)
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID, AXIS, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
STRONG_UP, STRONG_DOWN = 1.5, 0.67


def tr_num(x, d: int = 0) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if math.isnan(v):
        return "—"
    if math.isinf(v):
        return "∞" if v > 0 else "−∞"
    if round(v, d) == 0:
        v = 0.0
    s = f"{v:,.{d}f}"
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def tr_sig(x, sig: int = 5) -> str:
    """Significant-digit number in Turkish notation (unit costs)."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(v):
        return "—"
    s = f"{v:.{sig}g}"
    if "e" in s:
        return tr_num(v, 6)
    return s.replace(".", ",")


def tr_auto(x, max_dec: int = 3) -> str:
    """Up to max_dec decimals, trailing zeros removed, Turkish separators (e.g. 12.121 / 84,411 / 97,6)."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(v):
        return "—"
    for d in range(max_dec + 1):
        if abs(round(v, d) - v) < 1e-9 * max(1.0, abs(v)):
            return tr_num(v, d)
    return tr_num(v, max_dec)


def tr_money(x) -> str:
    return f"{tr_num(x, 1)} milyon USD"


def tr_money_total(x) -> str:
    return f"{tr_num(x, 1)} milyon USD ({tr_num(float(x) / 1000.0, 2)} milyar USD)"


def tr_pct(x, d: int = 1) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(v):
        return "—"
    txt = tr_num(100.0 * abs(v), d)
    return ("-%" if v < 0 and txt.strip("0,") else "%") + txt


def tr_units(x) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(v):
        return "—"
    return tr_num(v, 1 if abs(v) < 100 else 0)


def tr_month(m: str) -> str:
    y, mo = parse_month(m)
    return f"{AYLAR[mo - 1]} {y}"


def kat(c: str) -> str:
    return KATEGORI.get(c, c)


def series_label(sid: str) -> str:
    src, side, cat = sid.split(":")
    return f"{KAYNAK.get(src, src)} {side} – {kat(cat)}"


# ---------------------------------------------------------------------------
# Minimal document model rendered to HTML and Markdown
# ---------------------------------------------------------------------------

class Doc:
    def __init__(self, title: str):
        self.title = title
        self.blocks: list[tuple] = []

    def h(self, level: int, text: str) -> None:
        self.blocks.append(("h", level, text))

    def p(self, text: str) -> None:
        self.blocks.append(("p", text))

    def ul(self, items: list[str]) -> None:
        self.blocks.append(("ul", items))

    def table(self, header: list[str], rows: list[list[str]], numeric: list[int] | None = None,
              caption: str | None = None) -> None:
        if not rows:
            raise SbaiError(f"report: empty table {caption or header}")
        self.blocks.append(("table", header, rows, set(numeric or []), caption))

    def fig(self, name: str, png: bytes, caption: str) -> None:
        self.blocks.append(("fig", name, png, caption))

    def html(self, meta: str) -> str:
        css = """
body{font-family:"DejaVu Sans",system-ui,-apple-system,"Segoe UI",sans-serif;color:#191919;background:#f9f9f9;
margin:0;line-height:1.5}
main{max-width:1100px;margin:0 auto;padding:24px 32px;background:#fff}
h1{font-size:1.6em;margin:0.2em 0 0.3em}h2{font-size:1.3em;border-bottom:1px solid #e7e7e7;padding-bottom:4px;
margin-top:1.8em}h3{font-size:1.05em;margin-top:1.3em}
p,li{font-size:0.95em}.meta{color:#666;font-size:0.85em}
table{border-collapse:collapse;margin:8px 0 16px;font-size:0.85em;width:auto;max-width:100%}
th,td{border-bottom:1px solid #e7e7e7;padding:4px 8px;text-align:left;vertical-align:top}
th{background:#f4f4f4;font-weight:600}td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
caption{caption-side:top;text-align:left;color:#666;font-size:0.9em;padding:4px 0}
figure{margin:12px 0 20px}figure img{max-width:100%;height:auto;border:1px solid #eee}
figcaption{color:#666;font-size:0.85em}
.tablewrap{overflow-x:auto}
"""
        out = ['<!DOCTYPE html>', '<html lang="tr">', "<head>", '<meta charset="utf-8">',
               '<meta name="viewport" content="width=device-width, initial-scale=1">',
               f"<title>{html.escape(self.title)}</title>", f"<style>{css}</style>", "</head>", "<body><main>",
               f"<h1>{html.escape(self.title)}</h1>", f'<p class="meta">{html.escape(meta)}</p>']
        for b in self.blocks:
            kind = b[0]
            if kind == "h":
                lvl = min(6, b[1] + 1)
                out.append(f"<h{lvl}>{html.escape(b[2])}</h{lvl}>")
            elif kind == "p":
                out.append(f"<p>{html.escape(b[1])}</p>")
            elif kind == "ul":
                out.append("<ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in b[1]) + "</ul>")
            elif kind == "table":
                _, header, rows, num, caption = b
                t = ['<div class="tablewrap"><table>']
                if caption:
                    t.append(f"<caption>{html.escape(caption)}</caption>")
                t.append("<thead><tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in header) + "</tr></thead><tbody>")
                for r in rows:
                    t.append("<tr>" + "".join(
                        f'<td class="num">{html.escape(str(v))}</td>' if i in num else f"<td>{html.escape(str(v))}</td>"
                        for i, v in enumerate(r)) + "</tr>")
                t.append("</tbody></table></div>")
                out.append("".join(t))
            elif kind == "fig":
                _, name, png, caption = b
                b64 = base64.b64encode(png).decode("ascii")
                out.append(f'<figure><img src="data:image/png;base64,{b64}" alt="{html.escape(caption)}">'
                           f"<figcaption>{html.escape(caption)}</figcaption></figure>")
        out.append("</main></body></html>")
        return "\n".join(out) + "\n"

    def md(self, meta: str) -> str:
        def esc(s: str) -> str:
            return str(s).replace("|", "\\|").replace("\n", " ")
        out = [f"# {self.title}", "", f"_{meta}_", ""]
        for b in self.blocks:
            kind = b[0]
            if kind == "h":
                out += ["#" * (b[1] + 1) + " " + b[2], ""]
            elif kind == "p":
                out += [b[1], ""]
            elif kind == "ul":
                out += [f"- {i}" for i in b[1]] + [""]
            elif kind == "table":
                _, header, rows, num, caption = b
                if caption:
                    out += [f"**{caption}**", ""]
                out.append("| " + " | ".join(esc(c) for c in header) + " |")
                out.append("|" + "|".join("---:" if i in num else "---" for i in range(len(header))) + "|")
                out += ["| " + " | ".join(esc(v) for v in r) + " |" for r in rows]
                out.append("")
            elif kind == "fig":
                _, name, _, caption = b
                out += [f"![{caption}](figures/{name})", "", f"_{caption}_", ""]
        return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

def _need_file(p: Path, step: str) -> Path:
    if not p.is_file():
        raise SbaiError(f"{p} not found. Run `python -I -m sbai {step}` first.")
    return p


def _csv(p: Path, step: str, **kw) -> pd.DataFrame:
    return pd.read_csv(_need_file(p, step), keep_default_na=False, na_values=[""], **kw)


def load_inputs(settings: Settings) -> dict:
    out, proc = settings.path("outputs"), settings.path("processed")
    d = {
        "manifest": json.loads(_need_file(settings.manifest_path, "fetch").read_text(encoding="utf-8")),
        "quality": json.loads(_need_file(proc / "veri_kalite_raporu.json", "build").read_text(encoding="utf-8")),
        "panel": _csv(proc / "aylik_kayip_paneli.csv", "build", dtype={"month": str}),
        "partial": _csv(proc / "yarim_ay_kontrolu.csv", "build", dtype={"month": str}),
        "comparison": _csv(out / "model_karsilastirmasi.csv", "backtest", dtype={"key": str}),
        "fmonthly": read_forecasts(settings, "monthly", keep_default_na=False, na_values=[""],
                                   dtype={"origin": str, "target_month": str}),
        "enemy": _csv(out / "rusya_kayip_degeri.csv", "plan"),
        "own": _csv(out / "ukrayna_kayip_degeri.csv", "plan"),
        "bv_summary": _csv(out / "model_testi_dolar_ozeti.csv", "plan"),
        "need": _csv(out / "ukrayna_butce_ihtiyaci.csv", "plan"),
        "context": json.loads(_need_file(out / "butce_hesap_baglami.json", "plan").read_text(encoding="utf-8")),
        "unit_costs": load_unit_costs(settings),
        "official": load_official_budgets(settings),
    }
    for k in ("enemy", "own"):
        d[k]["priced"] = d[k]["priced"].astype(str).str.lower().map({"true": True, "false": False})
    d["panel"]["eligible"] = d["panel"]["eligible"].astype(str).str.lower().map({"true": True, "false": False})
    return d


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

def _mpl_setup() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": AXIS, "axes.linewidth": 0.8,
        "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.titlecolor": INK,
        "axes.titlesize": 10.5, "axes.titlelocation": "left", "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE, "legend.frameon": False,
        "axes.spines.top": False, "axes.spines.right": False, "xtick.major.size": 0, "ytick.major.size": 0,
        "svg.hashsalt": "sbai", "path.simplify": True})


def _grid(ax, axis: str = "x") -> None:
    ax.grid(axis=axis, color=GRID, linewidth=0.8, linestyle="-")
    ax.set_axisbelow(True)


def _fmt_axis(ax, axis: str = "x", d: int = 0) -> None:
    f = FuncFormatter(lambda v, _pos: tr_num(v, d))
    (ax.xaxis if axis == "x" else ax.yaxis).set_major_formatter(f)


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)
    return buf.getvalue()


def _fold(order: list[str], max_slots: int = 8) -> tuple[list[str], list[str]]:
    """Fixed category -> slot assignment (never cycled): with more than max_slots categories the first
    max_slots-1 of `order` keep their own hue and the rest are folded into 'Diğer'."""
    keep = order[: max_slots - 1] if len(order) > max_slots else order
    rest = [c for c in order if c not in keep]
    return keep, rest


def fig_enemy_stacked(enemy: pd.DataFrame, windows: list[int]) -> bytes:
    gs = enemy[(enemy["source"] == "gs") & (enemy["category"] != TOTAL) & enemy["priced"]]
    w5 = gs[gs["window"] == max(windows)].sort_values("value_usd_m", ascending=False)
    order = w5["category"].tolist()
    keep, rest = _fold(order)
    fig, ax = plt.subplots(figsize=(9.2, 2.6))
    ys = list(range(len(windows)))[::-1]
    for y, W in zip(ys, windows):
        g = gs[gs["window"] == W].set_index("category")["value_usd_m"]
        left = 0.0
        segs = [(kat(c), float(g[c])) for c in keep] + ([("Diğer", float(g[rest].sum()))] if rest else [])
        for k, (name, v) in enumerate(segs):
            ax.barh(y, v, left=left, height=0.3, color=PALETTE[k], edgecolor=SURFACE, linewidth=1.5,
                    label=name if W == windows[0] else None)
            left += v
        ax.text(left * 1.01, y, tr_money(left), va="center", ha="left", color=INK, fontsize=8.5)
    ax.set_yticks(ys, [f"{W} ay" for W in windows])
    _grid(ax, "x")
    _fmt_axis(ax, "x")
    ax.set_xlim(0, ax.get_xlim()[1] * 1.12)
    ax.set_xlabel("Tahmini değer (milyon USD)")
    ax.set_title("Düşman (GS) tahmini kayıp değeri — kategori kırılımı")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.28), ncol=4, fontsize=8, handlelength=1.0)
    return _png(fig)


def _month_ticks(months: list[str], step: int = 6) -> tuple[list[int], list[str]]:
    pos, lab = [], []
    for i, m in enumerate(months):
        y, mo = parse_month(m)
        if i % step == 0 or i == len(months) - 1:
            pos.append(i)
            lab.append(f"{AY_KISA[mo - 1]} {str(y)[2:]}")
    return pos, lab


def fig_forecasts(panel: pd.DataFrame, fm: pd.DataFrame, cats: list[str], end_month: str) -> bytes:
    fig, axes = plt.subplots(2, 2, figsize=(9.2, 6.0))
    for ax, c in zip(axes.ravel(), cats):
        sid = f"gs:RU:{c}"
        hist = panel[panel["series_id"] == sid].sort_values("month").tail(24)
        f = fm[fm["series_id"] == sid].sort_values("h")
        months = hist["month"].tolist() + f["target_month"].tolist()
        xh = np.arange(len(hist))
        xf = np.arange(len(hist), len(hist) + len(f))
        ax.plot(xh, hist["value"], color=PALETTE[0], linewidth=2, solid_capstyle="round", label="Gerçekleşen (aylık)")
        ax.plot(np.r_[xh[-1], xf], np.r_[hist["value"].iloc[-1], f["units"]], color=PALETTE[1], linewidth=2,
                solid_capstyle="round", label="Tahmin (LightGBM)")
        ax.plot(xf, f["units"], "o", color=PALETTE[1], markersize=4.5, markeredgecolor=SURFACE, markeredgewidth=1.2)
        ax.axvline(xh[-1] + 0.5, color=AXIS, linewidth=0.8)
        pos, lab = _month_ticks(months)
        ax.set_xticks(pos, lab)
        _grid(ax, "y")
        _fmt_axis(ax, "y")
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.set_title(f"{kat(c)} (adet/ay)")
    for ax in axes.ravel()[len(cats):]:
        ax.set_visible(False)
    h, lab = axes.ravel()[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, fontsize=8.5, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle(f"En büyük 4 düşman kategorisi (GS): son 24 ay ve {tr_month(month_add(end_month, 1))} – "
                 f"{tr_month(month_add(end_month, len(f)))} tahmini",
                 x=0.01, ha="left", fontsize=10.5, color=INK)
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    return _png(fig)


def fig_need(need: pd.DataFrame, names: dict[str, str]) -> bytes:
    combos = sorted(int(w) for w in need["window"].unique())
    w5 = need[need["window"] == need["window"].max()]
    order = w5.sort_values("need_usd_m", ascending=False)["category_id"].tolist()
    keep, rest = _fold(order)
    fig, ax = plt.subplots(figsize=(9.2, 2.8))
    ys = list(range(len(combos)))[::-1]
    for y, W in zip(ys, combos):
        g = need[need["window"] == W].set_index("category_id")["need_usd_m"]
        segs = [(names[c], float(g[c])) for c in keep] + ([("Diğer (" + ", ".join(names[c] for c in rest) + ")",
                                                            float(g[rest].sum()))] if rest else [])
        left = 0.0
        for k, (name, v) in enumerate(segs):
            ax.barh(y, v, left=left, height=0.36, color=PALETTE[k], edgecolor=SURFACE, linewidth=1.5,
                    label=name if W == combos[0] else None)
            left += v
        ax.text(left * 1.01, y, tr_money(left), va="center", ha="left", color=INK, fontsize=8)
    ax.set_yticks(ys, [f"{W} ay" for W in combos])
    _grid(ax, "x")
    _fmt_axis(ax, "x")
    ax.set_xlim(0, ax.get_xlim()[1] * 1.15)
    ax.set_xlabel("İhtiyaç (milyon USD)")
    ax.set_title("Kendi ihtiyaç bütçesi — pencereye göre kategori kırılımı")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.28), ncol=2, fontsize=8, handlelength=1.0)
    return _png(fig)


# ---------------------------------------------------------------------------
# Report sections
# ---------------------------------------------------------------------------

def _gs_values(d: dict, W: int) -> pd.DataFrame:
    e = d["enemy"]
    return e[(e["source"] == "gs") & (e["window"] == W)]


def _total(tab: pd.DataFrame, source: str, W: int, col: str = "value_usd_m") -> float:
    r = tab[(tab["source"] == source) & (tab["window"] == W) & (tab["category"] == TOTAL)]
    if len(r) != 1:
        raise SbaiError(f"report: missing TOTAL row for {source} W={W}")
    return float(r[col].iat[0])


def _strong_change(d: dict, end_month: str) -> dict[str, float]:
    """forecast(h=5) / y(end_month) per series id (inf if y = 0 < forecast, NaN if both are 0)."""
    fm, panel = d["fmonthly"], d["panel"]
    last = panel[panel["month"] == end_month].set_index("series_id")["value"]
    hmax = int(fm["h"].max())
    out = {}
    for r in fm[fm["h"] == hmax].itertuples(index=False):
        y = float(last.get(r.series_id, math.nan))
        p = float(r.units)
        out[r.series_id] = (p / y if y > 0 else (math.inf if p > 0 else math.nan))
    return out


def _is_strong(r: float) -> bool:
    return math.isfinite(r) and (r > STRONG_UP or r < STRONG_DOWN) or (math.isinf(r) and r > 0)


def build_report(settings: Settings, d: dict) -> tuple[Doc, dict, list[tuple[str, bytes]]]:
    cfg = settings.cfg
    windows = [int(w) for w in cfg["forecast"]["report_windows"]]
    names = {c["id"]: c["name_tr"] for c in settings.mappings["own_budget_categories"]}
    q, panel, comp, need, ctx = d["quality"], d["panel"], d["comparison"], d["need"], d["context"]
    end_month = q["end_month"]
    pm = month_add(end_month, 1)
    test_window = int(cfg["forecast"]["test_window_months"])
    first_origin, last_origin = month_add(end_month, -test_window), month_add(end_month, -1)
    kappa = float(need["kappa"].iat[0])
    figs: list[tuple[str, bytes]] = []
    doc = Doc(cfg["report"]["title"])
    _mpl_setup()

    # ---------- figures ----------
    gs5 = _gs_values(d, max(windows))
    gs5 = gs5[(gs5["category"] != TOTAL) & gs5["priced"]].sort_values("value_usd_m", ascending=False)
    top4 = gs5["category"].head(4).tolist()
    F = {
        "fig1_dusman_deger.png": fig_enemy_stacked(d["enemy"], windows),
        "fig2_tahmin_top4.png": fig_forecasts(panel, d["fmonthly"], top4, end_month),
        "fig3_ihtiyac.png": fig_need(need, names),
    }
    figs = list(F.items())

    # ---------- shared numbers ----------
    enemy_tot = {W: _total(d["enemy"], "gs", W) for W in windows}
    need_tot = need.groupby("window")[["replacement_usd_m", "threat_usd_m", "need_usd_m"]].sum()
    strong = _strong_change(d, end_month)

    # ===== 1. Yönetici özeti =====
    doc.h(1, "1. Yönetici özeti")
    doc.p(f"Veri {tr_month(end_month)} sonuna kadar tam aylar içerir (son tam ay: {end_month}); tahminler "
          f"{tr_month(pm)} – {tr_month(month_add(end_month, max(windows)))} dönemini kapsar. Düşman = Rusya (RU), "
          f"kendi taraf = Ukrayna (UA). Düşman kayıpları yalnızca GS iddialarından, kendi kayıplarımız yalnızca Oryx'in "
          f"Ukrayna listesinden alınır. Para birimi: milyon USD. Değerler, tahmin edilen kayıp adetlerinin belgelenmiş "
          f"ortalama birim maliyetlerle çarpımıdır (düşmanın kayıplarını yerine koymak için yapacağı harcamanın bir "
          f"göstergesi).")
    rows = []
    for W in windows:
        g = _gs_values(d, W)
        g = g[(g["category"] != TOTAL) & g["priced"]].sort_values("value_usd_m", ascending=False)
        top3 = "; ".join(f"{kat(r.category)} {tr_money(r.value_usd_m)}" for r in g.head(3).itertuples(index=False))
        rows.append([f"{W} ay", tr_money_total(enemy_tot[W]), top3, tr_money_total(need_tot.loc[W, "need_usd_m"])])
    doc.table(["Pencere", "Düşman tahmini değer (GS)", "En büyük 3 kategori", "Kendi ihtiyaç"], rows,
              numeric=[1, 3], caption="Pencere bazında özet")
    rows = []
    for j in names:
        rows.append([names[j]] + [tr_pct(need[(need["window"] == W) & (need["category_id"] == j)]["share"].iat[0])
                                  for W in windows])
    doc.table(["Kendi kategori"] + [f"Pay, {W} ay" for W in windows], rows, numeric=list(range(1, len(windows) + 1)),
              caption="Kendi ihtiyacın kategori payları")
    g3 = _gs_values(d, 3)
    g3 = g3[(g3["category"] != TOTAL) & g3["priced"]].sort_values("value_usd_m", ascending=False)
    share_threat = need_tot.loc[3, "threat_usd_m"] / need_tot.loc[3, "need_usd_m"]
    top_need3 = need[need["window"] == 3].sort_values("need_usd_m", ascending=False).head(3)
    doc.p(f"Yorum: GS iddialarına dayalı LightGBM tahminine göre önümüzdeki 3 ayda düşman kayıplarının tahmini değeri "
          f"{tr_money_total(enemy_tot[3])}; bunun {tr_pct(g3['value_usd_m'].iat[0] / enemy_tot[3])} kadarı "
          f"{kat(g3['category'].iat[0])} kaleminden gelir. Kendi ihtiyacın {tr_pct(share_threat)} kadarı tehdit "
          f"karşılığından (κ = {tr_num(kappa, 4)} × eşlenmiş düşman değeri), kalanı Oryx'e göre kendi kayıplarımızın "
          f"ikamesinden oluşur. 3 aylık pencerede en büyük ihtiyaç kalemleri: "
          + "; ".join(f"{r.name_tr} {tr_money(r.need_usd_m)} ({tr_pct(r.share)})" for r in top_need3.itertuples(index=False))
          + f". Projenin sonucu, {'/'.join(str(W) for W in windows)} aylık pencereler için kendi kategorilerimiz "
          f"bazında bu ihtiyaç tutarlarıdır (outputs/ukrayna_butce_ihtiyaci.csv); sabit bir bütçe varsayılmadığından ayrıca bir "
          f"bütçe dağıtma (tahsis) adımı yoktur. Sonuçlar birim maliyet, κ ve tehdit eşlemesi varsayımlarına "
          f"duyarlıdır ve nedensel bir iddia içermez.")
    # SPEC §18.5: one sentence on what drives the split of the need, with the computed shares
    thr_sh = [need_tot.loc[W, "threat_usd_m"] / need_tot.loc[W, "need_usd_m"] for W in windows]
    uav_sh = [float(_gs_values(d, W).set_index("category").loc["uav", "value_usd_m"]) / enemy_tot[W] for W in windows]
    doc.p(f"Duyarlılık: ihtiyacın {tr_pct(min(thr_sh))}–{tr_pct(max(thr_sh))} kadarı tehdit kaynaklıdır "
          f"({', '.join(str(W) for W in windows)} ay) ve İHA kalemi, birim maliyeti çok belirsiz olduğu "
          f"hâlde düşman değerinin (GS) {tr_pct(min(uav_sh))}–{tr_pct(max(uav_sh))} kadarını oluşturur; bu "
          f"nedenle ihtiyacın kategorilere dağılımı esas olarak threat_map, κ ve İHA birim maliyeti varsayımlarını "
          f"yansıtır.")

    # ===== 2. Veri kaynakları ve doğrulama =====
    doc.h(1, "2. Veri kaynakları ve doğrulama")
    src_info = q["sources"]
    rows = []
    for s in d["manifest"]["sources"]:
        if s["id"] == cfg["sources"]["gs"]["id"]:
            files = src_info["gs"]["files"]
            rng = f"{min(v['first_date'] for v in files.values())} – {max(v['last_date'] for v in files.values())}"
        else:
            rng = f"{src_info['oryx']['first_date']} – {src_info['oryx']['last_date']}"
        rows.append([s["id"], s["repo_url"], s["commit_sha"], s["commit_date_iso"], tr_num(len(s["files"])), rng])
    doc.table(["Kaynak", "Depo", "Commit", "Commit tarihi", "Dosya", "Tarih aralığı"], rows, numeric=[4],
              caption="Ham veri kaynakları (data/raw/MANIFEST.json)")
    rows = []
    uc = d["unit_costs"]
    for c, r in uc.iterrows():
        rows.append([f"{kat(c)} ({c})", tr_sig(r["unit_cost_usd_m"]) if r["priced"] else "fiyatlanmadı",
                     r["derivation"], f"{r['source_title']} {r['source_date']}".strip()])
    doc.table(["Kategori", "Birim maliyet (milyon USD)", "Türetme (dosyadaki özgün metin)", "Kaynak"], rows,
              numeric=[1], caption="Birim maliyetler (config/reference/birim_fiyatlar.csv; türetme ve kaynak sütunları "
                                   "referans dosyasından aynen alınmıştır, ondalık ayırıcı noktadır)")
    ob = d["official"]
    used = ob[((ob["measure"] == "sipri_milex") & (ob["period"] == str(cfg["planner"]["kappa_year"])))
              | ((ob["country"] == "RUS") & (ob["measure"] == "national_defence")
                 & ob["period"].isin(sorted({m[:4] for m in ctx["target_months"]})))
              | ((ob["country"] == "UKR") & (ob["measure"] == "defence_security_usd"))
              | ((ob["country"] == "FX") & (ob["measure"] == "rub_per_usd"))]
    rows = [[r.country, r.period, r.measure, tr_auto(r.value_num), r.unit, r.status, r.source_title]
            for r in used.itertuples(index=False)]
    doc.table(["Ülke", "Dönem", "Ölçü", "Değer", "Birim", "Durum", "Kaynak"], rows, numeric=[3],
              caption="Kullanılan resmî bütçe satırları (config/reference/resmi_butceler.csv)")
    doc.p("Bu çalışmada sentetik, simüle edilmiş veya uydurulmuş veri kullanılmamıştır.")
    doc.p("Doğrulama: tüm sayılar iki ham kaynaktan (GS günlük kümülatif iddiaları ve Oryx günlük anlık görüntüleri) "
          "veya config/reference altındaki küratörlü referans dosyalarından gelir. T1 testi MANIFEST'teki her dosyanın "
          "sha256 özetini ve commit kimliklerini yeniden doğrular; T11 testi kaynak kodu statik olarak tarar ve "
          "rastgele sayı üreteçlerinin (NumPy'nin ve Python'un rastgele sayı modülleri) ya da örnek/sahte veri üreten "
          "kütüphanelerin (scikit-learn örnek veri kümeleri, sahte veri kütüphaneleri) kullanımını yasaklar. T2–T5 aylık "
          "serileri ham dosyalardan, T13 geriye dönük test satırlarını, metrikleri, model karşılaştırma tablosunu ve "
          "nihai LightGBM tahminlerini panelden bağımsız olarak yeniden hesaplar. Her adım, tükettiği ara/çıktı dosyalarının "
          "(build için MANIFEST.json'un) ve okuduğu yapılandırma/referans dosyalarının (config/default.yaml ve "
          "eslestirmeler.yaml; plan ve report için ayrıca birim_fiyatlar.csv ve resmi_butceler.csv) sha256 özetlerini "
          "kaydeder; bu dosyalardan biri bir adım çalıştıktan sonra değişirse, o adımın çıktılarını kullanan sonraki "
          "adım 'stale outputs' hatasıyla durur. T12 bunu aylik_kayip_paneli.csv ve ukrayna_butce_ihtiyaci.csv'de tek bayt "
          "değişikliğiyle ve plan'dan sonra birim_fiyatlar.csv ile threat_map değişikliğiyle doğrular; ham dosyaların "
          "MANIFEST'e uygunluğunu build adımı ve T1 denetler. Eksik değerler hiçbir zaman doldurulmaz.")

    # ===== 3. Veri kalitesi =====
    doc.h(1, "3. Veri kalitesi")
    rows = [[series_label(s["series_id"]), s["start"], str(s["n_months"]), "Evet" if s["eligible"] else "Hayır",
             str(s["n_clipped"])] for s in q["series"]]
    doc.table(["Seri", "Başlangıç", "Ay sayısı", "Tahmine uygun (≥ 24 ay)", "Kırpılan ay"], rows, numeric=[2, 4],
              caption=f"Seriler ({q['n_series']} seri, {q['n_eligible']} uygun; dönem {q['start_month']} – {end_month})")
    te = q["taxonomy_events"]
    ev = pd.DataFrame(te["rows"])
    ev["artifact"] = (ev["d_sum"] - ev["flow"]).abs()
    ev = ev.sort_values(["artifact", "date"], ascending=[False, True]).head(8)
    doc.p(f"Oryx akış kuralı (rev. 4): bir kategorinin tür listesi değişmediyse günlük akış, kategori toplamının "
          f"farkıdır. Liste değiştiyse yalnızca iki günde de bulunan listelerin farkı ile doğrulanmış saf yeniden "
          f"adlandırmaların (eski liste → yeni liste, mappings.oryx_renames) farkı toplanır. Bir tarafın geçerli liste "
          f"adları kümesi değiştiği günlerde (null'a eşlenen listeler dahil; ör. 2026-05'te keşif İHA'sı ve İKA "
          f"listelerinin kaldırılması) o tarafın tüm kategorilerinde akış 0'ın altına inemez: bu günlerdeki negatif "
          f"değerler kayıp değil, kalemlerin kategoriler arasında yeniden sınıflandırılmasıdır. Toplam {te['count']} "
          f"olay satırı; bunların {te.get('n_floored', 0)} tanesinde akış 0'a sabitlendi. Günlük akışlar ve olaylar ham "
          f"dosyaların doğrulanması için her iki taraf için de hesaplanır; panele ise yalnızca "
          f"{', '.join(q['oryx_sides']['kept'])} tarafının Oryx serileri girer (rev. 9). En büyük artefaktlı örnekler:")
    doc.table(["Taraf", "Kategori", "Tarih", "d_sum", "d_cont", "d_rename", "Kullanılan akış", "Yeni listeler",
               "Kalkan listeler"],
              [[r.side, kat(r.category), r.date, tr_num(r.d_sum), tr_num(r.d_cont), tr_num(r.d_rename),
                tr_num(r.flow), r.new_types or "—", r.gone_types or "—"] for r in ev.itertuples(index=False)],
              numeric=[3, 4, 5, 6])
    ls = pd.DataFrame(q["level_shift"])
    rows = []
    for r in ls.itertuples(index=False):
        flag = ("↑ güçlü artış" if math.isfinite(r.ratio) and r.ratio > STRONG_UP else
                "↓ güçlü azalış" if math.isfinite(r.ratio) and r.ratio < STRONG_DOWN else "")
        rows.append([series_label(r.series_id), tr_num(r.mean_last6, 1), tr_num(r.mean_prev_year, 1),
                     tr_num(r.ratio, 2), flag])
    lsx = ls.set_index("series_id")

    def _shift(label: str, sid: str) -> str:
        r = float(lsx.loc[sid, "ratio"])
        if not math.isfinite(r):
            return f"{label} için oran tanımsızdır"
        return f"{label} {tr_num(r, 2)} katına " + ("çıkmıştır" if r >= 1 else "inmiştir")

    doc.p(f"Seviye kayması (bilgi amaçlı): son 6 ayın ortalaması / bir yıl önceki aynı 6 ayın ortalaması "
          f"({ls['last6_months'].iat[0]} ve {ls['prev_year_months'].iat[0]}). Bu orana göre 2026'da "
          f"{_shift('GS İHA serisi', 'gs:RU:uav')}, {_shift('GS araç serisi', 'gs:RU:vehicles')}; bu yapısal "
          f"kırılmalar tahmin belirsizliğini büyütür. Oranı > {tr_num(STRONG_UP, 1)} olan seriler '↑ güçlü artış', "
          f"< {tr_num(STRONG_DOWN, 2)} olanlar '↓ güçlü azalış' olarak işaretlenmiştir.")
    doc.table(["Seri", "Son 6 ay ort.", "Önceki yıl ort.", "Oran", "İşaret"], rows, numeric=[1, 2, 3])
    rows = [[series_label(r["series_id"]), r["natural_start"], r["override_start"], str(r["n_dropped_months"])]
            for r in q["series_start_overrides"]]
    if rows:
        doc.p("Seri başlangıç düzeltmeleri (panel.series_start_overrides):")
        doc.table(["Seri", "Doğal başlangıç", "Kullanılan başlangıç", "Çıkarılan ay"], rows, numeric=[3])
    part = d["partial"]
    fm = d["fmonthly"]
    days_in = calendar.monthrange(*parse_month(pm))[1]
    rows = []
    n_days = None
    for r in part[part["source"] == "gs"].itertuples(index=False):
        f1 = float(fm[(fm["series_id"] == r.series_id) & (fm["h"] == 1)]["units"].iat[0])
        n_days = int(r.days_covered)
        expected = f1 * r.days_covered / days_in
        pace = r.flow_so_far / expected if expected > 0 else math.nan
        rows.append([series_label(r.series_id), tr_units(r.flow_so_far), tr_units(expected), tr_num(pace, 2)])
    label = f"{AYLAR[parse_month(pm)[1] - 1]} ilk {n_days} gün temposu / tahmin"
    doc.p(f"Kısmi ay sağlama kontrolü ({tr_month(pm)}, ilk {n_days} gün; yalnızca gösterim — eğitimde veya "
          f"değerlendirmede kullanılmaz): tempo = gerçekleşen akış / (tahmin(h=1) × {n_days} / {days_in}).")
    doc.table(["Seri", f"Gerçekleşen ({n_days} gün)", "Tahmine göre beklenen", label], rows, numeric=[1, 2, 3])

    # ===== 4. Yöntem =====
    doc.h(1, "4. Yöntem")
    fc = cfg["forecast"]
    doc.ul([
        "Aylık panel: GS kümülatif iddialarının ay sonu farkları (düzeltmeler düşülerek) ve Oryx günlük anlık "
        "görüntülerinin günlük farklarının aylık toplamı; negatif aylık değerler 0'a kırpılır ve raporlanır.",
        "Oryx günlük akışı (rev. 4): liste değişmeyen kategorilerde toplam farkı; liste değişen kategorilerde süren "
        "listelerin ve doğrulanmış saf yeniden adlandırmaların farkı; tarafın liste kümesinin değiştiği günlerde o "
        "tarafın her kategorisinde akış = max(fark, 0) (yeniden sınıflandırma negatif kayıp sayılmaz).",
        "Karşılaştırılan 3 model: naive (son ayın değeri; en basit kıyas noktası), ets (log1p ölçeğinde sönümlü "
        "toplamsal trendli üstel düzeltme; başarısızlıkta son 3 ay ortalaması), lgbm (tüm uygun serilerde eğitilen "
        "global LightGBM, her ufuk için ayrı doğrudan model).",
        "LightGBM özellikleri (yalnızca t ve öncesi veri): log1p gecikmeler 1–6, 3/6/12 aylık ortalamalar, 6 aylık "
        "standart sapma, momentum (lag1−lag2, lag1−lag4), 6 aylık ortalamadan sapma, kategori ve grup, GS personel/"
        "topçu/İHA dışsal değişkenleri ve eş seri (aynı kategoride çatışmanın öbür tarafı: GS RU ↔ Oryx UA; eş seri "
        "yoksa boş). Takvim özellikleri yoktur (rev. 3): az "
        "sayıda yıllık döngüde tek seferlik rejim değişimlerini mevsimsellik gibi ezberliyordu. Hedef: "
        "log1p(y_{t+h}) − log1p(ma3_t).",
        f"Nihai model: tüm uygun seriler (en az {fc['min_history_months']} aylık geçmiş) ve tüm ufuklar (h = 1–5) "
        f"için tek model, LightGBM kullanılır (her ufuk için tüm serilerde ortak eğitilen ayrı bir doğrudan model; "
        f"başlangıç T = {end_month}, eğitim satırları t + h ≤ T). Geçmişi kısa olan seriler (yalnızca "
        f"{', '.join(series_label(s['series_id']) for s in q['series'] if not s['eligible']) or '—'}) son 3 ayın "
        f"ortalamasıyla (ma3) tahmin edilir. Seri bazında model seçimi ve tahmin aralığı yoktur; tahmin tek bir "
        f"değerdir.",
        f"Model karşılaştırması (geriye dönük test): yalnızca son {test_window} ay; başlangıçlar T = {first_origin} – "
        f"{last_origin}, ufuklar T + h ≤ {end_month} olacak şekilde. Her tahmin yalnızca T ve öncesindeki veriyi "
        f"kullanır; LightGBM her (T, h) için yeniden eğitilir. Üç modelin tümü tüm uygun serilerde çalıştırılır "
        f"ve MASE ile karşılaştırılır (bölüm 5).",
        "Pencere toplamları (1, 3, 5 ay): aylık tahminlerin toplamı.",
        f"Bütçe planı: ikame_j = kendi (Oryx UA) kayıplarının değeri; tehdit_j = κ × Σ_c threat_map[c][j] × düşman "
        f"değeri_c; κ = UKR / RUS SIPRI {cfg['planner']['kappa_year']} askerî harcaması = {tr_num(kappa, 6)}.",
        "Sonuç, 1/3/5 aylık pencereler için kategori bazında ihtiyaçtır (ihtiyaç_j = ikame_j + tehdit_j). Sabit bir "
        "bütçe kısıtı olmadığından doğrusal programlama ile bütçe dağıtma adımı kaldırılmıştır (rev. 10).",
    ])

    # ===== 5. Model karşılaştırması =====
    doc.h(1, "5. Model karşılaştırması")
    H = [int(h) for h in fc["horizons"]]
    ov = comp[comp["scope"] == "overall"].sort_values("rank")
    n_cells = int(ov["n_cells"].max())
    n_bt_series = n_cells // len(H)
    final = fc["final_model"]
    M = lambda m: MODEL_TR.get(m, m)  # noqa: E731
    doc.p(f"Geriye dönük test yalnızca son {test_window} ayı kapsar: başlangıç ayları T = {first_origin} – "
          f"{last_origin}; her başlangıçta modeller yalnızca T ve öncesindeki veriyle kurulur ve T + h ≤ {end_month} "
          f"olan ufuklar değerlendirilir (seri başına h = 1 için {test_window}, h = {max(H)} için "
          f"{test_window - max(H) + 1} test noktası). Her (seri, ufuk) çifti bir hücredir: {n_bt_series} seri × "
          f"{len(H)} ufuk = {n_cells} hücre. Hücre MASE'si, o hücredeki test noktalarının mutlak hatasının, serinin T'ye "
          f"kadarki ortalama aylık değişimine bölümünün ortalamasıdır (MASE < 1: hata, serinin tipik aylık "
          f"değişiminden küçük). Bir hücreyi en düşük MASE'li model 'kazanır' (eşitlikte daha basit model).")
    doc.p(f"Nihai tahminde, projenin ana modeli olarak tüm uygun seriler ve tüm ufuklar için LightGBM kullanılır; "
          f"aşağıdaki tablolar seçim için değil, LightGBM'in basit modellere göre nerede iyi ve nerede zayıf olduğunu "
          f"göstermek içindir.")
    rows = [[str(int(r.rank)), M(r.model), tr_num(r.mase_mean, 3), tr_num(r.mase_median, 3),
             f"{int(r.wins)} ({tr_pct(r.win_share, 0)})", "—" if r.model == "naive" else tr_pct(r.beats_naive_share, 0)]
            for r in ov.itertuples(index=False)]
    doc.table(["Sıra", "Model", "Ortalama MASE", "Medyan MASE", "Kazandığı hücre sayısı", "Naive'i yenme oranı"], rows,
              numeric=[0, 2, 3, 4, 5],
              caption=f"Genel sıralama (ortalama MASE'ye göre; {n_cells} hücre, son {test_window} ay)")

    def _scope_rows(scope: str, keys: list[str], label) -> list[list[str]]:
        out_rows = []
        for k in keys:
            g = comp[(comp["scope"] == scope) & (comp["key"] == k)].sort_values("rank")
            best = g.iloc[0]
            fin = g[g["model"] == final].iloc[0]
            nai = g[g["model"] == "naive"].iloc[0]
            top = g[g["wins"] == g["wins"].max()]
            out_rows.append([label(k), M(best["model"]), tr_num(best["mase_mean"], 3),
                             f"{tr_num(fin['mase_mean'], 3)} ({int(fin['rank'])}.)", tr_num(nai["mase_mean"], 3),
                             f"{', '.join(M(m) for m in top['model'])} ({int(top['wins'].iat[0])}/"
                             f"{int(top['n_cells'].iat[0])})"])
        return out_rows

    hdr = ["En iyi model", "Ort. MASE", "LightGBM ort. MASE (sıra)", "Naive ort. MASE", "En çok kazanan (hücre)"]
    doc.table(["Ufuk"] + hdr, _scope_rows("horizon", [str(h) for h in H], lambda k: f"h = {k}"),
              numeric=[2, 3, 4], caption="Ufka göre en iyi model (ortalama MASE)")
    groups = [g for g in ["gs_RU", "oryx_UA"] if g in set(comp.loc[comp["scope"] == "group", "key"])]
    doc.table(["Grup"] + hdr, _scope_rows("group", groups, lambda k: GRUP.get(k, k)),
              numeric=[2, 3, 4], caption="Veri grubuna göre en iyi model (ortalama MASE)")

    # findings: generated only from the numbers in model_karsilastirmasi.csv
    best_mean = ov.iloc[0]
    best_med = ov.sort_values(["mase_median", "rank"]).iloc[0]
    most_wins = ov[ov["wins"] == ov["wins"].max()]
    fo = ov[ov["model"] == final].iloc[0]
    no = ov[ov["model"] == "naive"].iloc[0]
    worst = ov.iloc[-1]
    hz = comp[comp["scope"] == "horizon"]
    h_win = [k for k in map(str, H) if hz[(hz["key"] == k) & (hz["model"] == final)]["rank"].iat[0] == 1]
    h_lose = [(k, hz[(hz["key"] == k) & (hz["rank"] == 1)]["model"].iat[0]) for k in map(str, H) if k not in h_win]
    gr = comp[comp["scope"] == "group"]
    g_rank = {k: int(gr[(gr["key"] == k) & (gr["model"] == final)]["rank"].iat[0]) for k in groups}
    ct = comp[comp["scope"] == "category"]
    cats_all = sorted(set(ct["key"]))
    cats_first = [k for k in cats_all if ct[(ct["key"] == k) & (ct["model"] == final)]["rank"].iat[0] == 1]
    bul = []
    if best_mean["model"] == best_med["model"]:
        bul.append(f"Genel olarak en iyi model {M(best_mean['model'])}: hem ortalama MASE "
                   f"({tr_num(best_mean['mase_mean'], 3)}) hem medyan MASE ({tr_num(best_mean['mase_median'], 3)}) "
                   f"en düşüktür.")
    else:
        bul.append(f"Ortalama MASE'ye göre en iyi model {M(best_mean['model'])} ({tr_num(best_mean['mase_mean'], 3)}), "
                   f"medyan MASE'ye göre en iyi model {M(best_med['model'])} ({tr_num(best_med['mase_median'], 3)}). "
                   + ("Tüm modellerde ortalama MASE medyandan yüksektir; yani hata dağılımı sağa çarpıktır ve az "
                      "sayıda hücredeki büyük hatalar ortalamayı yükseltir."
                      if (ov["mase_mean"] > ov["mase_median"]).all() else ""))
    bul.append(f"LightGBM genel sıralamada {int(fo['rank'])}. sıradadır (ortalama MASE {tr_num(fo['mase_mean'], 3)}, "
               f"medyan {tr_num(fo['mase_median'], 3)}); {n_cells} hücrenin {int(fo['wins'])} tanesini kazanır ve "
               f"hücrelerin {tr_pct(fo['beats_naive_share'], 0)} kadarında naive'den daha düşük MASE'ye sahiptir. "
               + ("En çok hücre kazanan model" if len(most_wins) == 1 else "En çok hücre kazanan modeller (eşit)")
               + f": {', '.join(M(m) for m in most_wins['model'])} ({int(most_wins['wins'].iat[0])} hücre).")
    txt = (f"Ufuklara göre LightGBM, ortalama MASE'de "
           + (f"h = {', '.join(h_win)} için en iyi modeldir" if h_win else "hiçbir ufukta en iyi model değildir"))
    if h_lose:
        txt += "; " + ", ".join(f"h = {k} için en iyi model {M(m)}" for k, m in h_lose)
    bul.append(txt + ".")
    bul.append("Gruplara göre LightGBM'in sırası: " + ", ".join(f"{GRUP.get(k, k)} {r}." for k, r in g_rank.items())
               + f"; kategori bazında ({len(cats_all)} kategori) LightGBM {len(cats_first)} kategoride ortalama MASE'de "
               f"birinci sıradadır" + (f" ({', '.join(kat(c) for c in cats_first)})." if cats_first else "."))
    bul.append(f"Basit modeller: naive (son değer) genel sıralamada {int(no['rank'])}. sıradadır (ortalama MASE "
               f"{tr_num(no['mase_mean'], 3)}); en zayıf model {M(worst['model'])} (ortalama MASE "
               f"{tr_num(worst['mase_mean'], 3)}"
               + ("" if worst["model"] == "naive" else f", naive'i hücrelerin yalnızca "
                  f"{tr_pct(worst['beats_naive_share'], 0)} kadarında yener") + ").")
    doc.p("Bulgular (yalnızca yukarıdaki sayılardan):")
    doc.ul(bul)
    bv = d["bv_summary"]
    rows = [[str(int(r.h)), tr_pct(r.mape_lgbm), tr_pct(r.mape_naive), str(int(r.n_points))]
            for r in bv.itertuples(index=False)]
    doc.table(["h", "MAPE LightGBM", "MAPE naive", "Nokta"], rows, numeric=[0, 1, 2, 3],
              caption="Parasallaştırılmış GS toplamı (fiyatlı kategorilerin değeri) için geriye dönük test MAPE'si, "
                      f"son {test_window} ay")

    # ===== 6. Düşman harcama tahmini =====
    doc.h(1, "6. Düşman harcama tahmini")
    doc.p(f"Düşman kayıplarının tek kaynağı GS iddialarıdır (Oryx yalnızca kendi kayıplarımız için kullanılır). "
          f"Birim = LightGBM tahmini (pencere içindeki aylık tahminlerin toplamı); "
          f"değer = birim × birim maliyet; düşük–yüksek "
          f"sütunu birim maliyet duyarlılığıdır (×{tr_num(cfg['costing']['sensitivity_multipliers'][0], 1)} ve "
          f"×{tr_num(cfg['costing']['sensitivity_multipliers'][1], 1)}). 'Güçlü değişim öngörüsü': tahmin(h=5) / "
          f"{end_month} değeri > {tr_num(STRONG_UP, 2)} veya < {tr_num(STRONG_DOWN, 2)}. Fiyatlanmamış kategoriler "
          f"para toplamlarına dahil edilmez.")
    for W in windows:
        g = _gs_values(d, W)
        rows = []
        body = g[g["category"] != TOTAL].sort_values(["priced", "value_usd_m"], ascending=[False, False])
        for r in body.itertuples(index=False):
            ratio = strong.get(r.series_id, math.nan)
            note = []
            if _is_strong(ratio):
                note.append("güçlü değişim öngörüsü")
            if not r.priced:
                note.append("fiyatlanmadı")
            if not r.eligible:
                note.append("yetersiz geçmiş (ma3)")
            rows.append([kat(r.category), tr_units(r.units),
                         tr_sig(r.unit_cost_usd_m) if r.priced else "—",
                         tr_money(r.value_usd_m) if r.priced else "—",
                         f"{tr_num(r.value_low_usd_m, 1)} – {tr_num(r.value_high_usd_m, 1)}" if r.priced else "—",
                         tr_num(ratio, 2), ", ".join(note)])
        t = g[g["category"] == TOTAL].iloc[0]
        rows.append(["TOPLAM (fiyatlı)", "—", "—", tr_money_total(t["value_usd_m"]),
                     f"{tr_num(t['value_low_usd_m'], 1)} – {tr_num(t['value_high_usd_m'], 1)}", "—", ""])
        doc.table(["Kategori", "Birim (adet)", "Birim maliyet", "Değer", "Düşük – yüksek maliyet",
                   "Tahmin(h=5)/son ay", "Not"], rows, numeric=[1, 2, 3, 4, 5],
                  caption=f"GS – {W} aylık pencere ("
                          + (tr_month(pm) if W == 1 else f"{tr_month(pm)} – {tr_month(month_add(end_month, W))}") + ")")
    doc.fig("fig1_dusman_deger.png", F["fig1_dusman_deger.png"],
            "Şekil 1 – GS düşman tahmini değeri, 1/3/5 aylık pencereler, kategori kırılımı (ilk 7 kategori + Diğer)")
    doc.fig("fig2_tahmin_top4.png", F["fig2_tahmin_top4.png"],
            "Şekil 2 – W = 5 değerine göre en büyük 4 düşman kategorisi: son 24 ay ve LightGBM tahmini (h = 1–5; her "
            "ufuk ayrı bir doğrudan model olduğundan tahmin yolu ufuklar arasında sıçrayabilir)")

    # ===== 7. İhtiyaç bütçesi =====
    doc.h(1, "7. İhtiyaç bütçesi")
    doc.p(f"İhtiyaç = ikame (kendi kayıplarımızın değeri, Oryx UA) + tehdit karşılığı (κ = {tr_num(kappa, 6)} × "
          f"threat_map ile eşlenen düşman değeri, kaynak: GS). Bu tablolar projenin nihai çıktısıdır: "
          f"{'/'.join(str(W) for W in windows)} aylık pencereler için kendi kategorilerimiz bazında ihtiyaç "
          f"(outputs/ukrayna_butce_ihtiyaci.csv). Sabit bir bütçe varsayılmadığından dağıtılacak bir bütçe yoktur; doğrusal "
          f"programlama ile tahsis adımı tasarım gereği kaldırılmıştır (rev. 10).")
    for W in windows:
        rows = []
        for j in names:
            r = need[(need["window"] == W) & (need["category_id"] == j)].iloc[0]
            rows.append([names[j], tr_num(r["replacement_usd_m"], 1), tr_num(r["threat_usd_m"], 1),
                         tr_num(r["need_usd_m"], 1), tr_pct(r["share"])])
        tt = need_tot.loc[W]
        rows.append(["TOPLAM", tr_num(tt["replacement_usd_m"], 1), tr_num(tt["threat_usd_m"], 1),
                     tr_num(tt["need_usd_m"], 1), "%100,0"])
        doc.table(["Kategori", "İkame", "Tehdit", "Toplam", "Pay"], rows, numeric=list(range(1, 5)),
                  caption=f"{W} aylık ihtiyaç (milyon USD); toplam = {tr_money_total(tt['need_usd_m'])}")
    doc.fig("fig3_ihtiyac.png", F["fig3_ihtiyac.png"], "Şekil 3 – Pencereye göre ihtiyaç bütçesi")
    eo, oo = ctx["enemy_official_budget"], ctx["own_official_budget"]
    rows = [[f"{w['window']} ay", tr_money(w["official_budget_usd_m"]), tr_money(w["forecast_enemy_value_usd_m"]),
             tr_pct(w["ratio_forecast_to_official"]), ", ".join(w["statuses"])] for w in eo["per_window"]]
    doc.table(["Pencere", "RUS resmî savunma bütçesi (aylık/12)", "Tahmini düşman değeri", "Oran", "Bütçe durumu"],
              rows, numeric=[1, 2, 3],
              caption=f"Makullük bağlamı (yalnızca bilgi): RUS 'national defence' bütçesi, kur {tr_num(ctx['fx']['rub_per_usd'], 3)} "
                      f"RUB/USD ({ctx['fx']['period']})")
    rows = [[f"{w['window']} ay", tr_money(w["official_budget_usd_m"]), tr_money(w["need_usd_m"]),
             tr_pct(w["ratio_need_to_official"]), ", ".join(w["months_using_2026_proxy"]) or "—"]
            for w in oo["per_window"]]
    doc.table(["Pencere", "UKR resmî savunma-güvenlik bütçesi (aylık/12)", "Kendi ihtiyaç", "Oran",
               "2026 vekil kullanılan aylar"], rows, numeric=[1, 2, 3],
              caption=f"UKR 2026 savunma ve güvenlik bütçesi {tr_num(oo['annual_bn_usd'], 1)} milyar USD "
                      f"({oo['status']}); 2027 ayları için 2026 vekil olarak kullanılmıştır")

    # ===== 8. Varsayımlar ve sınırlılıklar =====
    doc.h(1, "8. Varsayımlar ve sınırlılıklar")
    Wmax = max(windows)
    ue = need[(need["window"] == Wmax) & (need["category_id"] == "uas_ew")].iloc[0]
    uav_note = (f"Oryx yalnızca enkazı fotoğraflanıp tanınan İHA'ları sayar; keşif İHA listesi Mayıs 2026'da kesildi, "
                f"muharebe İHA sayıları ise neredeyse sıfırdır. Bu nedenle Oryx İHA serileri panelden çıkarılmıştır; "
                f"kendi İHA ikame ihtiyacı 0'dır ve "
                f"'{names['uas_ew']}' bütçesi neredeyse tamamen tehdit tarafından gelir ({Wmax} ay: ikame "
                f"{tr_money(ue['replacement_usd_m'])}, tehdit {tr_money(ue['threat_usd_m'])}).")
    # SPEC §17.7b (rev. 4b): the vehicles row of threat_map is a policy assumption; described from the mappings in use
    tv = settings.mappings["threat_map"].get("vehicles") or {}
    lg = need[(need["window"] == Wmax) & (need["category_id"] == "logistics")].iloc[0]
    threat_note = ("threat_map (düşman kategorisi → kendi yetenek alanı eşlemesi) ve κ politika varsayımlarıdır. "
                   "Eşleme revizyonu (rev. 4b): düşmanın araç kayıpları ('vehicles') "
                   + ", ".join(f"%{tr_num(100 * w, 0)} '{names[j]}'" for j, w in tv.items())
                   + " olarak eşlenir (araç hareketinin İHA/elektronik harp ve ateş desteğiyle engellenmesi; önceki "
                   f"sürümde tamamı '{names['logistics']}' kategorisine gidiyordu). ")
    if float(lg["threat_usd_m"]) == 0.0:
        threat_note += (f"Böylece kendi '{names['logistics']}' ihtiyacı yalnızca kendi araç kayıplarımızın "
                        f"ikamesinden gelir ({Wmax} ay: {tr_money(lg['replacement_usd_m'])}).")
    else:
        threat_note += (f"'{names['logistics']}' ihtiyacı ({Wmax} ay): ikame {tr_money(lg['replacement_usd_m'])}, "
                        f"tehdit {tr_money(lg['threat_usd_m'])}.")
    jumps = sorted(((float(r.ratio), r.series_id) for r in ls.itertuples(index=False)
                    if r.series_id.startswith("gs:") and math.isfinite(r.ratio) and r.ratio > STRONG_UP), reverse=True)
    shift_note = ("2026'daki yapısal değişimler geçmişe dayalı modellerin güvenilirliğini azaltır"
                  + (" (son 6 ayın bir yıl önceki aynı aylara oranı > " + tr_num(STRONG_UP, 1) + " olan GS serileri: "
                     + ", ".join(f"{kat(sid.split(':')[2])} {tr_num(r, 2)}×" for r, sid in jumps) + ")" if jumps else "")
                  + ". Tahminler tek bir değerdir (tahmin aralığı verilmez); olası hata büyüklüğü için bölüm 5'teki "
                    "geriye dönük test hatalarına bakılabilir.")
    uav_ratio = float(lsx.loc["gs:RU:uav", "ratio"])
    doc.ul([
        "GS rakamları Ukrayna Silahlı Kuvvetleri Genelkurmayı'nın resmî iddialarıdır; bağımsız olarak doğrulanmamıştır "
        "ve muhtemelen abartılıdır.",
        "Oryx yalnızca görsel olarak doğrulanmış kayıpları içerir; bu nedenle bir alt sınırdır ve kaybın gerçekleştiği "
        "tarihi değil belgelenme tarihini yansıtır (toplu güncellemeler aylık akışlarda sıçramalara yol açar). Oryx "
        "burada yalnızca kendi kayıplarımız (UA) için kullanıldığından ikame ihtiyacı da bir alt sınır niteliğindedir; "
        "düşman tarafı yalnızca GS'ye dayanır ve bağımsız bir kaynakla karşılaştırılmaz.",
        "Birim maliyetler, Forbes Ukraine temelli toplamlardan (index.minfin.com.ua) türetilmiş ortalama örtük "
        "değerlerdir; İHA birim maliyeti özellikle belirsizdir (GS İHA sayıları son 6 ayda bir yıl önceki aynı "
        f"ayların {tr_num(uav_ratio, 2)} katıdır ve tür karışımı bilinmiyor; gerçek ortalama birim maliyet çok daha "
        "düşük olabilir). Kendi kayıplarımıza aynı ortalamalar uygulanmıştır.",
        "Personel maliyeti yalnızca işe alım (imza) primini kapsar; maaş, ölüm/yaralanma tazminatları dahil değildir.",
        threat_note,
        "Mühimmat, yakıt, maaşlar ve dış yardım modellenmemiştir; özel teçhizat ve insansız kara araçları "
        "fiyatlanmamıştır ve para toplamlarına girmez.",
        shift_note,
        uav_note,
        "LightGBM tüm seriler için tek model olarak kullanılır"
        + (f"; bölüm 5'e göre geriye dönük testte genel sıralamada {int(fo['rank'])}. sıradadır ve bazı ufuk/gruplarda "
           f"başka modeller daha düşük ortalama MASE vermiştir."
           if int(fo["rank"]) > 1 or h_lose or any(r > 1 for r in g_rank.values())
           else "; bölüm 5'e göre geriye dönük testte tüm ufuk ve gruplarda en düşük ortalama MASE'ye sahiptir."),
        "RUS 2027 savunma bütçesi taslaktır; UKR için 2027 aylarında 2026 bütçesi vekil olarak kullanılmıştır. Resmî "
        "bütçe karşılaştırmaları yalnızca makullük bağlamıdır.",
        "Sonuçlar tahmine dayalı ve korelasyoneldir; hiçbir nedensel iddia içermez.",
    ])

    # ===== 9. Nasıl çalıştırılır =====
    doc.h(1, "9. Nasıl çalıştırılır")
    doc.ul([
        "pip install --break-system-packages -e .",
        "python -I -m sbai all [--window 3] [--latest]",
        "Adım adım: python -I -m sbai fetch → build → backtest → forecast → plan [--window W] → report",
        "Testler: python -I -m pytest -q",
        "Çıktılar: outputs/ (CSV, rapor.html, rapor.md, figures/, calistirma_ozeti.json, run.log), data/processed/ "
        "(panel ve kalite raporu).",
    ])

    # ===== run summary =====
    def _cmp(scope: str) -> list[dict]:
        g = comp[comp["scope"] == scope].sort_values(["key", "rank"])
        return [{"key": r.key, "model": r.model, "rank": int(r.rank), "mase_mean": r.mase_mean,
                 "mase_median": r.mase_median, "wins": int(r.wins), "n_cells": int(r.n_cells),
                 "beats_naive_share": r.beats_naive_share} for r in g.itertuples(index=False)]

    summary = {
        "generated_at_utc": utc_now_iso(), "end_month": end_month, "forecast_months": [month_add(end_month, h)
                                                                                       for h in fc["horizons"]],
        "n_series": q["n_series"], "n_eligible": q["n_eligible"], "final_model": final,
        "backtest": {"origins": [first_origin, last_origin], "test_window_months": test_window, "n_cells": n_cells},
        "model_comparison_overall": _cmp("overall"),
        "best_model_by_horizon": [{"h": int(k), "model": hz[(hz["key"] == k) & (hz["rank"] == 1)]["model"].iat[0],
                                   "mase_mean": float(hz[(hz["key"] == k) & (hz["rank"] == 1)]["mase_mean"].iat[0])}
                                  for k in map(str, H)],
        "backtest_value_mape": [{"h": int(r.h), "lgbm": r.mape_lgbm, "naive": r.mape_naive}
                                for r in bv.itertuples(index=False)],
        "enemy_total_value_usd_m": {"gs": {str(W): enemy_tot[W] for W in windows}},
        "own_need_usd_m": [{"window": int(W), "replacement": r["replacement_usd_m"], "threat": r["threat_usd_m"],
                            "need": r["need_usd_m"]} for W, r in need_tot.iterrows()],
        "kappa": kappa,
        "figures": [n for n, _ in figs],
    }
    return doc, summary, figs


def consumed_files(settings: Settings) -> list[Path]:
    out, proc = settings.path("outputs"), settings.path("processed")
    files = [settings.manifest_path, proc / "veri_kalite_raporu.json", proc / "aylik_kayip_paneli.csv",
             proc / "yarim_ay_kontrolu.csv", out / "model_karsilastirmasi.csv",
             *forecast_files(settings, "monthly"), out / "rusya_kayip_degeri.csv", out / "ukrayna_kayip_degeri.csv",
             out / "model_testi_dolar_ozeti.csv", out / "ukrayna_butce_ihtiyaci.csv", out / "butce_hesap_baglami.json"]
    return files


def run_report(settings: Settings) -> dict:
    inputs = verify_inputs(settings, "report", consumed_files(settings),
                           config=config_files(settings, "unit_costs", "official_budgets"))
    d = load_inputs(settings)
    doc, summary, figs = build_report(settings, d)
    out = settings.path("outputs")
    fdir = settings.path("figures")
    fdir.mkdir(parents=True, exist_ok=True)
    for name, png in figs:
        (fdir / name).write_bytes(png)
        log.info("wrote %s", fdir / name)
    meta = (f"Oluşturulma (UTC): {summary['generated_at_utc']} · son tam ay: {summary['end_month']} · "
            f"seriler: {summary['n_series']} · sbai")
    write_text(doc.html(meta), out / "rapor.html")
    write_text(doc.md(meta), out / "rapor.md")
    write_json(summary, out / "calistirma_ozeti.json")
    write_step_meta(settings, "report", inputs, file_hashes(
        settings, [out / "rapor.html", out / "rapor.md", out / "calistirma_ozeti.json"] + [fdir / n for n, _ in figs]))
    return summary


def turkish_summary(settings: Settings, elapsed_s: float | None = None) -> str:
    out = settings.path("outputs")
    s = json.loads((out / "calistirma_ozeti.json").read_text(encoding="utf-8"))
    e = s["enemy_total_value_usd_m"]["gs"]
    need = {r["window"]: r for r in s["own_need_usd_m"]}
    ov = s["model_comparison_overall"]
    lines = ["", "=== sbai özet ===",
             f"Son tam ay: {s['end_month']} · seri sayısı: {s['n_series']} ({s['n_eligible']} tahmine uygun)",
             "Model karşılaştırması (son 12 ay, ortalama MASE): "
             + ", ".join(f"{r['rank']}. {r['model']} {tr_num(r['mase_mean'], 3)}" for r in ov)
             + f" · nihai model: {s['final_model']}",
             "Düşman (GS) tahmini değer: " + "; ".join(f"{W} ay {tr_money(v)}" for W, v in e.items()),
             "Kendi ihtiyaç: " + "; ".join(f"{W} ay {tr_money(need[int(W)]['need'])}" for W in e),
             f"κ = {tr_num(s['kappa'], 6)}",
             f"Kategori bazında ihtiyaç: {out / 'ukrayna_butce_ihtiyaci.csv'}"]
    lines.append(f"Rapor: {out / 'rapor.html'} ve {out / 'rapor.md'}")
    if elapsed_s is not None:
        lines.append(f"Toplam süre: {tr_num(elapsed_s, 1)} s")
    return "\n".join(lines)
