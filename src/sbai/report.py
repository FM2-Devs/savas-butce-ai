"""SPEC §13 — Turkish report: outputs/report.html (self-contained), outputs/report.md, outputs/figures/*.png and
outputs/run_summary.json. Every number shown is read from the pipeline's output files (nothing is invented).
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

from sbai.config import Settings  # noqa: E402
from sbai.costing import TOTAL, load_unit_costs  # noqa: E402
from sbai.optimizer import allocation_path, optimizer_config  # noqa: E402
from sbai.planner import load_official_budgets  # noqa: E402
from sbai.utils import (SbaiError, config_files, file_hashes, log, month_add, parse_month, utc_now_iso,  # noqa: E402
                        verify_inputs, write_json, write_step_meta, write_text)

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
GRUP = {"gs_RU": "GS – RU (iddia)", "oryx_RU": "Oryx – RU", "oryx_UA": "Oryx – UA"}
KAYNAK = {"gs": "GS", "oryx": "Oryx"}
MODEL_TR = {"naive": "naive (son değer)", "ma3": "ma3 (3 aylık ortalama)", "snaive12": "snaive12 (12 ay önceki)",
            "ets": "ets (sönümlü trend)", "lgbm": "lgbm (LightGBM)", "ens": "ens (ets+lgbm+ma3 ort.)",
            "ma3_fallback": "ma3_fallback"}
DURUM = {"optimal": "optimal", "floors_relaxed": "tabanlar gevşetildi", "no_need": "ihtiyaç yok"}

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


SHADOW_UNDEFINED = "tabanlar gevşetildiği için tanımsız"


def tr_shadow(value, status: str, d: int = 3) -> str:
    """Shadow value of the budget; SPEC §18.2: undefined (NaN) when the floors were relaxed."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        v = math.nan
    if status == "floors_relaxed":
        return SHADOW_UNDEFINED
    return tr_num(v, d)


def shadow_sentence(summary: dict) -> str:
    if summary["status"] == "floors_relaxed":
        return f"Bütçe kısıtının gölge değeri: {SHADOW_UNDEFINED}."
    return (f"Bütçe kısıtının gölge değeri: {tr_shadow(summary['shadow_value_per_usd_m'], summary['status'], 2)} "
            f"(ek 1 milyon USD'nin amaç fonksiyonunda sağladığı azalış).")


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
        "quality": json.loads(_need_file(proc / "quality_report.json", "build").read_text(encoding="utf-8")),
        "panel": _csv(proc / "monthly_panel.csv", "build", dtype={"month": str}),
        "partial": _csv(proc / "partial_month.csv", "build", dtype={"month": str}),
        "selection": _csv(out / "model_selection.csv", "backtest"),
        "intervals": _csv(out / "backtest_intervals.csv", "backtest", dtype={"origin": str}),
        "fmonthly": _csv(out / "forecasts_monthly.csv", "forecast", dtype={"origin": str, "target_month": str}),
        "enemy": _csv(out / "enemy_spending_forecast.csv", "plan"),
        "own": _csv(out / "own_loss_forecast.csv", "plan"),
        "bv_summary": _csv(out / "backtest_value_summary.csv", "plan"),
        "need": _csv(out / "budget_need.csv", "plan"),
        "context": json.loads(_need_file(out / "planner_context.json", "plan").read_text(encoding="utf-8")),
        "alloc_summary": _csv(out / "allocations_summary.csv", "optimize"),
        "sweep": _csv(out / "budget_sweep.csv", "all"),
        "unit_costs": load_unit_costs(settings),
        "official": load_official_budgets(settings),
    }
    for k in ("enemy", "own"):
        d[k]["priced"] = d[k]["priced"].astype(str).str.lower().map({"true": True, "false": False})
    d["panel"]["eligible"] = d["panel"]["eligible"].astype(str).str.lower().map({"true": True, "false": False})
    return d


def example_runs(settings: Settings, d: dict) -> list[dict]:
    """Example (0.8 and 1.0 x need) and other (user) optimizer runs found in allocations_summary.csv."""
    ocfg = optimizer_config(settings)
    totals = d["need"].groupby(["window", "scenario"])["need_usd_m"].sum()
    runs = []
    for r in d["alloc_summary"].itertuples(index=False):
        total = float(totals.loc[(int(r.window), r.scenario)])
        frac = next((f for f in ocfg.example_fractions if math.isclose(r.budget_usd_m, f * total, rel_tol=1e-9)), None)
        p = allocation_path(settings, int(r.window), r.scenario, float(r.budget_usd_m))
        alloc = _csv(p, "optimize")
        runs.append({"window": int(r.window), "scenario": r.scenario, "budget": float(r.budget_usd_m),
                     "fraction": frac, "total_need": total, "summary": r._asdict(), "alloc": alloc})
    return runs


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
    w5 = gs[gs["window"] == max(windows)].sort_values("value_p50", ascending=False)
    order = w5["category"].tolist()
    keep, rest = _fold(order)
    fig, ax = plt.subplots(figsize=(9.2, 2.6))
    ys = list(range(len(windows)))[::-1]
    for y, W in zip(ys, windows):
        g = gs[gs["window"] == W].set_index("category")["value_p50"]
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
    ax.set_xlabel("Tahmini değer, P50 (milyon USD)")
    ax.set_title("Düşman (GS) tahmini kayıp değeri — kategori kırılımı (P50)")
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


def fig_fans(panel: pd.DataFrame, fm: pd.DataFrame, cats: list[str], end_month: str) -> bytes:
    fig, axes = plt.subplots(2, 2, figsize=(9.2, 6.0))
    for ax, c in zip(axes.ravel(), cats):
        sid = f"gs:RU:{c}"
        hist = panel[panel["series_id"] == sid].sort_values("month").tail(24)
        f = fm[fm["series_id"] == sid].sort_values("h")
        months = hist["month"].tolist() + f["target_month"].tolist()
        xh = np.arange(len(hist))
        xf = np.arange(len(hist), len(hist) + len(f))
        ax.fill_between(xf, f["p10"], f["p90"], color=PALETTE[1], alpha=0.14, linewidth=0, label="P10–P90 aralığı")
        ax.plot(xh, hist["value"], color=PALETTE[0], linewidth=2, solid_capstyle="round", label="Gerçekleşen (aylık)")
        ax.plot(np.r_[xh[-1], xf], np.r_[hist["value"].iloc[-1], f["p50"]], color=PALETTE[1], linewidth=2,
                solid_capstyle="round", label="Tahmin P50")
        ax.plot(xf, f["p50"], "o", color=PALETTE[1], markersize=4.5, markeredgecolor=SURFACE, markeredgewidth=1.2)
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
    fig.legend(h, lab, loc="lower center", ncol=3, fontsize=8.5, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle(f"En büyük 4 düşman kategorisi (GS): son 24 ay ve {tr_month(month_add(end_month, 1))} – "
                 f"{tr_month(month_add(end_month, len(f)))} tahmini",
                 x=0.01, ha="left", fontsize=10.5, color=INK)
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    return _png(fig)


def fig_need(need: pd.DataFrame, names: dict[str, str]) -> bytes:
    combos = need[["window", "scenario"]].drop_duplicates().sort_values(["window", "scenario"]).values.tolist()
    w5 = need[(need["window"] == need["window"].max()) & (need["scenario"] == "p50")]
    order = w5.sort_values("need_usd_m", ascending=False)["category_id"].tolist()
    keep, rest = _fold(order)
    fig, ax = plt.subplots(figsize=(9.2, 3.8))
    ys = list(range(len(combos)))[::-1]
    for y, (W, s) in zip(ys, combos):
        g = need[(need["window"] == W) & (need["scenario"] == s)].set_index("category_id")["need_usd_m"]
        segs = [(names[c], float(g[c])) for c in keep] + ([("Diğer (" + ", ".join(names[c] for c in rest) + ")",
                                                            float(g[rest].sum()))] if rest else [])
        left = 0.0
        for k, (name, v) in enumerate(segs):
            ax.barh(y, v, left=left, height=0.36, color=PALETTE[k], edgecolor=SURFACE, linewidth=1.5,
                    label=name if (W, s) == tuple(combos[0]) else None)
            left += v
        ax.text(left * 1.01, y, tr_money(left), va="center", ha="left", color=INK, fontsize=8)
    ax.set_yticks(ys, [f"{W} ay – {s.upper()}" for W, s in combos])
    _grid(ax, "x")
    _fmt_axis(ax, "x")
    ax.set_xlim(0, ax.get_xlim()[1] * 1.15)
    ax.set_xlabel("İhtiyaç (milyon USD)")
    ax.set_title("Kendi ihtiyaç bütçesi — pencere ve senaryoya göre kategori kırılımı")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.2), ncol=2, fontsize=8, handlelength=1.0)
    return _png(fig)


def fig_allocation(alloc: pd.DataFrame, title: str) -> bytes:
    a = alloc[alloc["status"] == "active"].sort_values("need_usd_m")
    fig, ax = plt.subplots(figsize=(9.2, 0.42 * len(a) + 1.4))
    y = np.arange(len(a))
    ax.barh(y + 0.17, a["need_usd_m"], height=0.32, color=PALETTE[0], label="İhtiyaç")
    ax.barh(y - 0.17, a["allocation_usd_m"], height=0.32, color=PALETTE[1], label="Tahsis")
    for yy, v, cov in zip(y, a["allocation_usd_m"], a["coverage"]):
        ax.text(v, yy - 0.17, "  " + tr_pct(cov, 0), va="center", ha="left", color=INK, fontsize=8)
    ax.set_yticks(y, a["name_tr"])
    _grid(ax, "x")
    _fmt_axis(ax, "x")
    ax.set_xlim(0, ax.get_xlim()[1] * 1.08)
    ax.set_xlabel("milyon USD (etiket: karşılama oranı)")
    ax.set_title(title)
    ax.legend(loc="lower right", fontsize=8)
    return _png(fig)


def fig_sweep_shortfall(sweep: pd.DataFrame, W: int) -> bytes:
    fig, ax = plt.subplots(figsize=(9.2, 3.2))
    for k, s in enumerate(["p50", "p90"]):
        g = sweep[(sweep["window"] == W) & (sweep["scenario"] == s)].sort_values("fraction")
        ax.plot(g["fraction"], g["total_shortfall_usd_m"], color=PALETTE[k], linewidth=2, marker="o", markersize=4.5,
                markeredgecolor=SURFACE, markeredgewidth=1.2, label=f"{W} ay – {s.upper()}")
    _grid(ax, "y")
    _fmt_axis(ax, "y")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _p: tr_num(v, 1)))
    ax.set_xlabel("Bütçe / toplam ihtiyaç")
    ax.set_ylabel("Toplam açık (milyon USD)")
    ax.set_ylim(bottom=0)
    ax.set_title(f"Bütçe taraması: toplam karşılanmayan ihtiyaç ({W} aylık pencere)")
    ax.legend(fontsize=8)
    return _png(fig)


def fig_sweep_coverage(sweep: pd.DataFrame, W: int, s: str, names: dict[str, str], cap: float) -> bytes:
    g = sweep[(sweep["window"] == W) & (sweep["scenario"] == s)].sort_values("fraction")
    cols = [c for c in g.columns if c.startswith("coverage_") and g[c].notna().any()]
    n = len(cols)
    ncols = 4
    nrows = int(math.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(9.2, 2.0 * nrows + 0.6), sharex=True, sharey=True)
    axes = np.atleast_1d(axes).ravel()
    for ax, c in zip(axes, cols):
        ax.axhline(1.0, color=AXIS, linewidth=0.8)
        ax.plot(g["fraction"], g[c], color=PALETTE[0], linewidth=2, marker="o", markersize=3.5,
                markeredgecolor=SURFACE, markeredgewidth=1.0)
        ax.set_title(names[c[len("coverage_"):]], fontsize=8.5)
        _grid(ax, "y")
        ax.set_ylim(0, cap + 0.05)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: tr_pct(v, 0)))
        ax.set_xticks([0.5, 1.0, 1.5])
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _p: tr_num(v, 1)))
    for ax in axes[n:]:
        ax.set_visible(False)
    fig.suptitle(f"Bütçe taraması: kategori bazında karşılama oranı ({W} ay, {s.upper()}; yatay eksen: bütçe / ihtiyaç)",
                 x=0.01, ha="left", fontsize=10, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return _png(fig)


# ---------------------------------------------------------------------------
# Report sections
# ---------------------------------------------------------------------------

def _gs_values(d: dict, W: int) -> pd.DataFrame:
    e = d["enemy"]
    return e[(e["source"] == "gs") & (e["window"] == W)]


def _total(tab: pd.DataFrame, source: str, W: int, col: str = "value_p50") -> float:
    r = tab[(tab["source"] == source) & (tab["window"] == W) & (tab["category"] == TOTAL)]
    if len(r) != 1:
        raise SbaiError(f"report: missing TOTAL row for {source} W={W}")
    return float(r[col].iat[0])


def _strong_change(d: dict, end_month: str) -> dict[str, float]:
    """p50(h=5) / y(end_month) per series id (inf if y = 0 < p50, NaN if both are 0)."""
    fm, panel = d["fmonthly"], d["panel"]
    last = panel[panel["month"] == end_month].set_index("series_id")["value"]
    hmax = int(fm["h"].max())
    out = {}
    for r in fm[fm["h"] == hmax].itertuples(index=False):
        y = float(last.get(r.series_id, math.nan))
        p = float(r.p50)
        out[r.series_id] = (p / y if y > 0 else (math.inf if p > 0 else math.nan))
    return out


def _is_strong(r: float) -> bool:
    return math.isfinite(r) and (r > STRONG_UP or r < STRONG_DOWN) or (math.isinf(r) and r > 0)


def build_report(settings: Settings, d: dict) -> tuple[Doc, dict, list[tuple[str, bytes]]]:
    cfg = settings.cfg
    windows = [int(w) for w in cfg["forecast"]["report_windows"]]
    names = {c["id"]: c["name_tr"] for c in settings.mappings["own_budget_categories"]}
    q, panel, sel, need, ctx = d["quality"], d["panel"], d["selection"], d["need"], d["context"]
    end_month = q["end_month"]
    pm = month_add(end_month, 1)
    S_month = month_add(end_month, -int(cfg["forecast"]["test_window_months"]))   # SPEC §18.1
    kappa = float(need["kappa"].iat[0])
    runs = example_runs(settings, d)
    figs: list[tuple[str, bytes]] = []
    doc = Doc(cfg["report"]["title"])
    _mpl_setup()

    # ---------- figures ----------
    gs5 = _gs_values(d, max(windows))
    gs5 = gs5[(gs5["category"] != TOTAL) & gs5["priced"]].sort_values("value_p50", ascending=False)
    top4 = gs5["category"].head(4).tolist()
    ex = {(r["window"], r["scenario"], r["fraction"]): r for r in runs if r["fraction"] is not None}
    key = (3, "p50", 0.8)
    if key not in ex:
        raise SbaiError("report: the example allocation W=3, p50, 0.8 x need was not found; run `optimize` examples")
    main_run = ex[key]
    ocfg = optimizer_config(settings)
    F = {
        "fig1_dusman_deger.png": fig_enemy_stacked(d["enemy"], windows),
        "fig2_yelpaze_top4.png": fig_fans(panel, d["fmonthly"], top4, end_month),
        "fig3_ihtiyac.png": fig_need(need, names),
        "fig4_dagilim_W3_p50.png": fig_allocation(main_run["alloc"], "İhtiyaç ve optimal tahsis — 3 ay, P50, "
                                                  "bütçe = 0,8 × ihtiyaç"),
        "fig5_tarama_acik.png": fig_sweep_shortfall(d["sweep"], 3),
        "fig6_tarama_karsilama.png": fig_sweep_coverage(d["sweep"], 3, "p50", names, ocfg.cap),
    }
    figs = list(F.items())

    # ---------- shared numbers ----------
    enemy_tot = {W: _total(d["enemy"], "gs", W) for W in windows}
    oryx_tot = {W: _total(d["enemy"], "oryx", W) for W in windows}
    need_tot = need.groupby(["window", "scenario"])[["replacement_usd_m", "threat_usd_m", "need_usd_m"]].sum()
    strong = _strong_change(d, end_month)
    iv = d["intervals"].assign(group=d["intervals"]["series_id"].map(lambda s: "_".join(s.split(":")[:2])))
    # one-sided upper coverage of P90 (SPEC §17.8): actual <= p90  <=>  e <= q_hi (no interval -> not covered)
    iv = iv.assign(upper=(iv["basis"] != "none") & (iv["e"] <= iv["q_hi"]))
    s2 = sel.assign(group=sel["series_id"].map(lambda s: "_".join(s.split(":")[:2])))

    # ===== 1. Yönetici özeti =====
    doc.h(1, "1. Yönetici özeti")
    doc.p(f"Veri {tr_month(end_month)} sonuna kadar tam aylar içerir (son tam ay: {end_month}); tahminler "
          f"{tr_month(pm)} – {tr_month(month_add(end_month, max(windows)))} dönemini kapsar. Düşman = Rusya (RU), "
          f"kendi taraf = Ukrayna (UA). Para birimi: milyon USD. Değerler, tahmin edilen kayıp adetlerinin belgelenmiş "
          f"ortalama birim maliyetlerle çarpımıdır (düşmanın kayıplarını yerine koymak için yapacağı harcamanın bir "
          f"göstergesi).")
    rows = []
    for W in windows:
        g = _gs_values(d, W)
        g = g[(g["category"] != TOTAL) & g["priced"]].sort_values("value_p50", ascending=False)
        top3 = "; ".join(f"{kat(r.category)} {tr_money(r.value_p50)}" for r in g.head(3).itertuples(index=False))
        rows.append([f"{W} ay", tr_money_total(enemy_tot[W]), top3, tr_money_total(need_tot.loc[(W, "p50"), "need_usd_m"])])
    doc.table(["Pencere", "Düşman tahmini değer (GS, P50)", "En büyük 3 kategori", "Kendi ihtiyaç (P50)"], rows,
              numeric=[1, 3], caption="Pencere bazında özet (P50)")
    rows = []
    for j in names:
        rows.append([names[j]] + [tr_pct(need[(need["window"] == W) & (need["scenario"] == "p50")
                                              & (need["category_id"] == j)]["share"].iat[0]) for W in windows])
    doc.table(["Kendi kategori"] + [f"Pay, {W} ay" for W in windows], rows, numeric=list(range(1, len(windows) + 1)),
              caption="Kendi ihtiyacın kategori payları (P50)")
    a = main_run["alloc"]
    sm = main_run["summary"]
    rows = [[r.name_tr, tr_money(r.need_usd_m), tr_money(r.allocation_usd_m), tr_pct(r.coverage, 0)]
            for r in a.itertuples(index=False)]
    doc.table(["Kategori", "İhtiyaç", "Tahsis", "Karşılama"], rows, numeric=[1, 2, 3],
              caption=f"Optimal dağılım: 3 ay, P50, bütçe = 0,8 × ihtiyaç = {tr_money(main_run['budget'])} "
                      f"(durum: {DURUM.get(sm['status'], sm['status'])})")
    active = a[a["status"] == "active"]
    by_crit = active.sort_values("criticality", ascending=False).head(2)
    lo = active[active["coverage"] <= active["coverage"].min() + 1e-9]
    floored = [(names[j], f, float(active.loc[active["category_id"] == j, "coverage"].iat[0]))
               for j, f in ocfg.floors.items() if f > 0 and j in set(active["category_id"])]
    g3 = _gs_values(d, 3)
    g3 = g3[(g3["category"] != TOTAL) & g3["priced"]].sort_values("value_p50", ascending=False)
    share_threat = need_tot.loc[(3, "p50"), "threat_usd_m"] / need_tot.loc[(3, "p50"), "need_usd_m"]
    doc.p(f"Yorum: GS iddialarına dayalı tahmine göre önümüzdeki 3 ayda düşman kayıplarının tahmini değeri (P50) "
          f"{tr_money_total(enemy_tot[3])}; bunun {tr_pct(g3['value_p50'].iat[0] / enemy_tot[3])} kadarı "
          f"{kat(g3['category'].iat[0])} kaleminden gelir. Aynı dönem için Oryx'in görsel olarak doğrulanmış alt sınırı "
          f"çok daha düşüktür ({tr_money(oryx_tot[3])}). Kendi ihtiyacın {tr_pct(share_threat)} kadarı tehdit "
          f"karşılığından (κ = {tr_num(kappa, 4)} × eşlenmiş düşman değeri), kalanı Oryx'e göre kendi kayıplarımızın "
          f"ikamesinden oluşur. Bütçe ihtiyacın %80'i olduğunda optimizasyon, kritikliği en yüksek kategorileri "
          + ", ".join(f"{r.name_tr} (kritiklik {tr_num(r.criticality, 2)}, karşılama {tr_pct(r.coverage, 0)})"
                      for r in by_crit.itertuples(index=False))
          + " öne alır"
          + "".join(f"; {n} için %{tr_num(100 * f, 0)} taban korunur (karşılama {tr_pct(c, 0)})" for n, f, c in floored)
          + f"; en düşük karşılama {tr_pct(lo['coverage'].iat[0], 0)} ile {', '.join(lo['name_tr'])} "
          f"kategorilerindedir. {shadow_sentence(sm)} Sonuçlar birim maliyet, κ ve tehdit eşlemesi varsayımlarına "
          f"duyarlıdır ve nedensel bir iddia içermez.")
    # SPEC §18.5: one sentence on what drives the budget split, with the computed shares
    thr_sh = [need_tot.loc[(W, s), "threat_usd_m"] / need_tot.loc[(W, s), "need_usd_m"]
              for W in windows for s in ("p50", "p90")]
    uav_sh = [float(_gs_values(d, W).set_index("category").loc["uav", "value_p50"]) / enemy_tot[W] for W in windows]
    doc.p(f"Duyarlılık: ihtiyacın {tr_pct(min(thr_sh))}–{tr_pct(max(thr_sh))} kadarı tehdit kaynaklıdır "
          f"({', '.join(str(W) for W in windows)} ay; P50 ve P90) ve İHA kalemi, birim maliyeti çok belirsiz olduğu "
          f"hâlde düşman değerinin (GS, P50) {tr_pct(min(uav_sh))}–{tr_pct(max(uav_sh))} kadarını oluşturur; bu "
          f"nedenle bütçenin kategorilere dağılımı esas olarak threat_map, κ ve İHA birim maliyeti varsayımlarını "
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
              numeric=[1], caption="Birim maliyetler (config/reference/unit_costs.csv; türetme ve kaynak sütunları "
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
              caption="Kullanılan resmî bütçe satırları (config/reference/official_budgets.csv)")
    doc.p("Bu çalışmada sentetik, simüle edilmiş veya uydurulmuş veri kullanılmamıştır.")
    doc.p("Doğrulama: tüm sayılar iki ham kaynaktan (GS günlük kümülatif iddiaları ve Oryx günlük anlık görüntüleri) "
          "veya config/reference altındaki küratörlü referans dosyalarından gelir. T1 testi MANIFEST'teki her dosyanın "
          "sha256 özetini ve commit kimliklerini yeniden doğrular; T11 testi kaynak kodu statik olarak tarar ve "
          "rastgele sayı üreteçlerinin (NumPy'nin ve Python'un rastgele sayı modülleri) ya da örnek/sahte veri üreten "
          "kütüphanelerin (scikit-learn örnek veri kümeleri, sahte veri kütüphaneleri) kullanımını yasaklar. T2–T5 aylık "
          "serileri ham dosyalardan, T13 geriye dönük test satırlarını, metrikleri, model seçimini, üretim kantillerini "
          "ve nihai tahminleri panelden bağımsız olarak yeniden hesaplar. Her adım, tükettiği ara/çıktı dosyalarının "
          "(build için MANIFEST.json'un) ve okuduğu yapılandırma/referans dosyalarının (config/default.yaml ve "
          "mappings.yaml; plan ve report için ayrıca unit_costs.csv ve official_budgets.csv) sha256 özetlerini "
          "kaydeder; bu dosyalardan biri bir adım çalıştıktan sonra değişirse, o adımın çıktılarını kullanan sonraki "
          "adım 'stale outputs' hatasıyla durur. T12 bunu monthly_panel.csv ve budget_need.csv'de tek bayt "
          "değişikliğiyle ve plan'dan sonra unit_costs.csv ile threat_map değişikliğiyle doğrular; ham dosyaların "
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
          f"olay satırı; bunların {te.get('n_floored', 0)} tanesinde akış 0'a sabitlendi. En büyük artefaktlı örnekler:")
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
    doc.p("Seri başlangıç düzeltmeleri: Oryx birleşik İHA listesini keşif (hariç) ve muharebe listelerine böldüğü için "
          "(RU 2022-11-15, UA 2023-03-27) oryx:*:uav serilerinin önceki ayları farklı tanıma dayanır ve panelden "
          "çıkarılmıştır.")
    doc.table(["Seri", "Doğal başlangıç", "Kullanılan başlangıç", "Çıkarılan ay"], rows, numeric=[3])
    part = d["partial"]
    fm = d["fmonthly"]
    days_in = calendar.monthrange(*parse_month(pm))[1]
    rows = []
    n_days = None
    for r in part[part["source"] == "gs"].itertuples(index=False):
        p50 = float(fm[(fm["series_id"] == r.series_id) & (fm["h"] == 1)]["p50"].iat[0])
        n_days = int(r.days_covered)
        expected = p50 * r.days_covered / days_in
        pace = r.flow_so_far / expected if expected > 0 else math.nan
        rows.append([series_label(r.series_id), tr_units(r.flow_so_far), tr_units(expected), tr_num(pace, 2)])
    label = f"{AYLAR[parse_month(pm)[1] - 1]} ilk {n_days} gün temposu / tahmin"
    doc.p(f"Kısmi ay sağlama kontrolü ({tr_month(pm)}, ilk {n_days} gün; yalnızca gösterim — eğitimde veya "
          f"değerlendirmede kullanılmaz): tempo = gerçekleşen akış / (P50(h=1) × {n_days} / {days_in}).")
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
        "Aday modeller: naive (son ay), ma3 (son 3 ay ortalaması), snaive12 (12 ay önceki değer), ets (log1p ölçeğinde "
        "sönümlü toplamsal trendli üstel düzeltme; başarısızlıkta ma3), lgbm (tüm uygun serilerde eğitilen global "
        "LightGBM, her ufuk için ayrı doğrudan model), ens (ets, lgbm ve ma3 ortalaması).",
        "LightGBM özellikleri (yalnızca t ve öncesi veri): log1p gecikmeler 1–6, 3/6/12 aylık ortalamalar, 6 aylık "
        "standart sapma, momentum (lag1−lag2, lag1−lag4), 6 aylık ortalamadan sapma, kategori ve grup, GS personel/"
        "topçu/İHA dışsal değişkenleri ve eş seri (RU↔UA veya GS↔Oryx-RU). Takvim özellikleri yoktur (rev. 3): az "
        "sayıda yıllık döngüde tek seferlik rejim değişimlerini mevsimsellik gibi ezberliyordu. Hedef: "
        "log1p(y_{t+h}) − log1p(ma3_t).",
        f"Kayan başlangıçlı geriye dönük test: başlangıçlar "
        f"{month_add(cfg['panel']['start_month'], fc['min_history_months'] - 1)} – "
        f"{month_add(end_month, -1)}; her (başlangıç, ufuk) için LightGBM yeniden eğitilir; yalnızca başlangıçta en az "
        f"{fc['min_history_months']} aylık geçmişi olan uygun seriler değerlendirilir.",
        f"Seçim/test ayrımı (rev. 5): S = {S_month} olmak üzere hedef ayı ≤ S olan noktalar seçim penceresi, başlangıç "
        f"ayı ≥ S olan noktalar test penceresidir (hedefler S + h'den başlar). Başlangıcı S'den önce, hedefi S'den "
        f"sonra olan noktalar her iki pencereden de çıkarılır: model seçimi hedefi ≤ S olan bilgiyi kullandığından bu "
        f"noktaları test etmek gelecek bilgisi sızıntısı olurdu; bu noktalar yalnızca kalıntı havuzlarında kullanılır. "
        f"Her (seri, ufuk) için seçim "
        f"penceresinde en az {fc['min_selection_points']} noktası olan adaylardan en düşük ortalama MASE'li model "
        f"seçilir (eşitlikte basit model önce); hiçbiri yeterli değilse ens.",
        f"Tahmin aralıkları: log ölçeğinde çevrimiçi kayan pencereli split-conformal. Başlangıç T'de verilen aralık, "
        f"seçilen modelin hedef ayı ≤ T olan en son {fc['conformal_window']} kalıntısının %10 ve %90 kantillerini "
        f"kullanır (en az {fc['min_residuals_for_series_interval']} kalıntı; yoksa aynı grubun havuzu). Test noktaları "
        f"kendi başlangıçlarında verilen aralıkla değerlendirilir; nihai tahminin başlangıcı T = {end_month}.",
        "Pencere toplamları (1, 3, 5 ay) ve kategori toplamları P10/P90 için komonoton toplanır (ihtiyatlı).",
        f"Bütçe planı: ikame_j = kendi (Oryx UA) kayıplarının değeri; tehdit_j = κ × Σ_c threat_map[c][j] × düşman "
        f"değeri_c; κ = UKR / RUS SIPRI {cfg['planner']['kappa_year']} askerî harcaması = {tr_num(kappa, 6)}.",
        "Optimizasyon: dışbükey parçalı doğrusal açık cezası (bantlar %10/%20/%30/%40, cezalar 1/2/4/8), "
        "kritiklik ağırlığı c_j = (1−β) + β·T_j/ort(T), personel tabanı %90, tavan 1,25 × ihtiyaç; scipy linprog (HiGHS).",
    ])

    # ===== 5. Model başarımı =====
    doc.h(1, "5. Model başarımı")
    rows = []
    for grp in ["gs_RU", "oryx_RU", "oryx_UA", "Tümü"]:
        for h in fc["horizons"]:
            ss = s2[(s2["h"] == h) & ((s2["group"] == grp) | (grp == "Tümü"))]
            ii = iv[(iv["h"] == h) & ((iv["group"] == grp) | (grp == "Tümü"))]
            msel, mnai, mma3 = ss["test_mase_selected"].mean(), ss["test_mase_naive"].mean(), ss["test_mase_ma3"].mean()
            rows.append([GRUP.get(grp, grp), str(h), tr_num(msel, 3), tr_num(mnai, 3), tr_num(mma3, 3),
                         tr_pct(1 - msel / mnai), tr_pct(ii["covered"].mean()), tr_pct(ii["upper"].mean()),
                         str(len(ii))])
    doc.table(["Grup", "h", "MASE seçilen", "MASE naive", "MASE ma3", "Beceri (naive'e göre)",
               "P10–P90 kapsama (hedef %80)", "P90 üst kapsama (hedef %90)", "Test noktası"], rows,
              numeric=[1, 2, 3, 4, 5, 6, 7, 8],
              caption=f"Test penceresi (başlangıç ≥ S = {S_month}; hedefler {month_add(S_month, 1)} – {end_month}): "
                      f"seri MASE ortalamaları; beceri = 1 − MASE(seçilen)/MASE(naive); kapsama = P10–P90 içinde kalan "
                      f"test noktası payı")
    # SPEC §18.5: state the §18.1 test window and the number of test points per h
    per_series = iv.groupby(["h", "series_id"]).size().groupby("h").agg(["min", "max"])
    pts = ", ".join(str(int(r["min"])) if r["min"] == r["max"] else f"{int(r['min'])}–{int(r['max'])}"
                    for _, r in per_series.iterrows())
    doc.p(f"Test penceresi tanımı (rev. 5): S = {S_month} (son tam ay − {fc['test_window_months']} ay). Test "
          f"noktaları, başlangıcı S veya sonrası olan noktalardır (hedefler S + h'den başlar); seçim penceresi hedefi ≤ S "
          f"olan noktalardır; başlangıcı S'den önce ve hedefi S'den sonra olan noktalar ne seçimde ne testte (metrik, "
          f"kapsama, parasal MAPE) kullanılır. Böylece seri başına test noktası sayısı "
          f"h = {', '.join(str(int(h)) for h in per_series.index)} için sırasıyla {pts} olur.")
    up_h = iv.groupby("h")["upper"].mean()
    h_lo, h_hi = int(up_h.idxmin()), int(up_h.idxmax())
    if (up_h < 0.9).all():
        verdict = (f"Tüm ufuklarda nominal %90'ın altındadır (en düşük h={h_lo}: {tr_pct(up_h[h_lo])}, en yüksek "
                   f"h={h_hi}: {tr_pct(up_h[h_hi])}); yani P90 tahmini, nominal %10 yerine test noktalarının "
                   f"{tr_pct(1 - up_h[h_hi])}–{tr_pct(1 - up_h[h_lo])} kadarında aşılmıştır.")
    elif (up_h >= 0.9).all():
        verdict = "Tüm ufuklarda nominal %90'a ulaşır veya onu aşar."
    else:
        verdict = (f"Bazı ufuklarda nominal %90'ın altındadır (en düşük h={h_lo}: {tr_pct(up_h[h_lo])}, en yüksek "
                   f"h={h_hi}: {tr_pct(up_h[h_hi])}).")
    doc.p("Tek taraflı P90 kapsaması (test penceresi): gerçekleşen aylık değerin P90 tahminine eşit veya altında kaldığı "
          "test noktalarının payı (her nokta kendi başlangıcında verilen aralıkla değerlendirilir) — "
          + ", ".join(f"h={int(h)}: {tr_pct(v)}" for h, v in up_h.items()) + f". {verdict}")
    doc.p("P90 bütçe senaryosu için anlamı: P90 senaryosundaki ihtiyaç, bu seri-ay P90 tahminlerinden (düşmanın ve "
          "kendi tarafın kayıpları) türetilir. Geriye dönük test, tek bir seri-ay için gerçekleşen kaybın P90'ı "
          "yukarıdaki oranlarda aşmadığını gösterir; dolayısıyla P90 senaryosu ihtiyatlı bir üst senaryodur, kesin bir "
          "üst sınır değildir ve 2026'daki gibi rejim değişimlerinde aşılabilir. Pencere ve kategori toplamlarında "
          "P90'lar komonoton toplandığı için toplam düzeyindeki P90 tipik olarak daha ihtiyatlıdır; toplam düzeyindeki "
          "kapsama ayrıca test edilmemiştir.")
    freq = sel.groupby(["selected_model", "h"]).size().unstack(fill_value=0)
    rows = [[MODEL_TR.get(m, m)] + [str(int(freq.loc[m].get(h, 0))) for h in fc["horizons"]] + [str(int(freq.loc[m].sum()))]
            for m in fc["candidates"] if m in freq.index]
    doc.table(["Model"] + [f"h={h}" for h in fc["horizons"]] + ["Toplam"], rows,
              numeric=list(range(1, len(fc["horizons"]) + 2)), caption="Seçilen model sıklığı (seri × ufuk)")
    bv = d["bv_summary"]
    bvt = bv[bv["window"] == "test"]
    rows = [[str(int(r.h)), tr_pct(r.mape_selected), tr_pct(r.mape_naive), str(int(r.n_points))]
            for r in bvt.itertuples(index=False)]
    doc.table(["h", "MAPE seçilen", "MAPE naive", "Nokta"], rows, numeric=[0, 1, 2, 3],
              caption="Parasallaştırılmış GS toplamı için geriye dönük test MAPE'si (test penceresi)")

    # ===== 6. Düşman harcama tahmini =====
    doc.h(1, "6. Düşman harcama tahmini")
    doc.p(f"Birincil kaynak GS iddialarıdır. Birim değerleri P50 [P10–P90]; değer = birim × birim maliyet; düşük–yüksek "
          f"sütunu birim maliyet duyarlılığıdır (×{tr_num(cfg['costing']['sensitivity_multipliers'][0], 1)} ve "
          f"×{tr_num(cfg['costing']['sensitivity_multipliers'][1], 1)}). 'Güçlü değişim öngörüsü': P50(h=5) / "
          f"{end_month} değeri > {tr_num(STRONG_UP, 2)} veya < {tr_num(STRONG_DOWN, 2)}. Fiyatlanmamış kategoriler "
          f"para toplamlarına dahil edilmez.")
    for W in windows:
        g = _gs_values(d, W)
        rows = []
        body = g[g["category"] != TOTAL].sort_values(["priced", "value_p50"], ascending=[False, False])
        for r in body.itertuples(index=False):
            ratio = strong.get(r.series_id, math.nan)
            note = []
            if _is_strong(ratio):
                note.append("güçlü değişim öngörüsü")
            if not r.priced:
                note.append("fiyatlanmadı")
            if not r.eligible:
                note.append("yetersiz geçmiş (ma3)")
            band = (f"[{tr_units(r.units_p10)} – {tr_units(r.units_p90)}]"
                    if math.isfinite(r.units_p10) and math.isfinite(r.units_p90) else "[aralık yok]")
            rows.append([kat(r.category), f"{tr_units(r.units_p50)} {band}",
                         tr_sig(r.unit_cost_usd_m) if r.priced else "—",
                         tr_money(r.value_p50) if r.priced else "—",
                         f"{tr_num(r.value_p50_low, 1)} – {tr_num(r.value_p50_high, 1)}" if r.priced else "—",
                         tr_num(ratio, 2), ", ".join(note)])
        t = g[g["category"] == TOTAL].iloc[0]
        rows.append(["TOPLAM (fiyatlı)", "—", "—", tr_money_total(t["value_p50"]),
                     f"{tr_num(t['value_p50_low'], 1)} – {tr_num(t['value_p50_high'], 1)}", "—",
                     f"P10–P90: {tr_num(t['value_p10'], 1)} – {tr_num(t['value_p90'], 1)}"])
        doc.table(["Kategori", "Birim P50 [P10–P90]", "Birim maliyet", "Değer P50", "Düşük – yüksek maliyet",
                   "P50(h=5)/son ay", "Not"], rows, numeric=[1, 2, 3, 4, 5],
                  caption=f"GS – {W} aylık pencere ("
                          + (tr_month(pm) if W == 1 else f"{tr_month(pm)} – {tr_month(month_add(end_month, W))}") + ")")
    e = d["enemy"]
    oc = sorted(set(e[(e["source"] == "oryx") & (e["category"] != TOTAL) & e["priced"]]["category"]))
    rows = []
    for c in oc + [TOTAL]:
        row = [kat(c) if c != TOTAL else "TOPLAM (fiyatlı)"]
        for W in windows:
            vg = e[(e["source"] == "gs") & (e["window"] == W) & (e["category"] == c)]["value_p50"]
            vo = e[(e["source"] == "oryx") & (e["window"] == W) & (e["category"] == c)]["value_p50"]
            row += [tr_num(vg.iat[0], 1) if len(vg) else "—", tr_num(vo.iat[0], 1) if len(vo) else "—"]
        rows.append(row)
    hdr = ["Kategori"]
    for W in windows:
        hdr += [f"GS {W} ay", f"Oryx {W} ay"]
    doc.table(hdr, rows, numeric=list(range(1, 2 * len(windows) + 1)),
              caption="Oryx-RU karşılaştırması: tahmini değer P50 (milyon USD); Oryx görsel olarak doğrulanmış alt "
                      "sınırdır")
    doc.fig("fig1_dusman_deger.png", F["fig1_dusman_deger.png"],
            "Şekil 1 – GS düşman tahmini değeri (P50), 1/3/5 aylık pencereler, kategori kırılımı (ilk 7 kategori + Diğer)")
    doc.fig("fig2_yelpaze_top4.png", F["fig2_yelpaze_top4.png"],
            "Şekil 2 – W = 5 değerine göre en büyük 4 düşman kategorisi: son 24 ay ve P10/P50/P90 tahmin yelpazesi "
            "(model her ufuk için ayrı seçildiğinden P50 yolu ufuklar arasında sıçrayabilir)")

    # ===== 7. İhtiyaç bütçesi =====
    doc.h(1, "7. İhtiyaç bütçesi")
    doc.p(f"İhtiyaç = ikame (kendi kayıplarımızın değeri, Oryx UA) + tehdit karşılığı (κ = {tr_num(kappa, 6)} × "
          f"threat_map ile eşlenen düşman değeri, kaynak: {cfg['planner']['enemy_source'].upper()}).")
    for W in windows:
        rows = []
        for j in names:
            r = {s: need[(need["window"] == W) & (need["scenario"] == s) & (need["category_id"] == j)].iloc[0]
                 for s in ("p50", "p90")}
            rows.append([names[j]] + [v for s in ("p50", "p90") for v in
                                      (tr_num(r[s]["replacement_usd_m"], 1), tr_num(r[s]["threat_usd_m"], 1),
                                       tr_num(r[s]["need_usd_m"], 1), tr_pct(r[s]["share"]))])
        tt = {s: need_tot.loc[(W, s)] for s in ("p50", "p90")}
        rows.append(["TOPLAM"] + [v for s in ("p50", "p90") for v in
                                  (tr_num(tt[s]["replacement_usd_m"], 1), tr_num(tt[s]["threat_usd_m"], 1),
                                   tr_num(tt[s]["need_usd_m"], 1), "%100,0")])
        doc.table(["Kategori", "P50 ikame", "P50 tehdit", "P50 toplam", "P50 pay", "P90 ikame", "P90 tehdit",
                   "P90 toplam", "P90 pay"], rows, numeric=list(range(1, 9)),
                  caption=f"{W} aylık ihtiyaç (milyon USD); toplam P50 = {tr_money_total(tt['p50']['need_usd_m'])}")
    doc.fig("fig3_ihtiyac.png", F["fig3_ihtiyac.png"], "Şekil 3 – Pencere ve senaryoya göre ihtiyaç bütçesi")
    eo, oo = ctx["enemy_official_budget"], ctx["own_official_budget"]
    rows = [[f"{w['window']} ay", tr_money(w["official_budget_usd_m"]), tr_money(w["forecast_enemy_value_p50_usd_m"]),
             tr_pct(w["ratio_forecast_to_official"]), ", ".join(w["statuses"])] for w in eo["per_window"]]
    doc.table(["Pencere", "RUS resmî savunma bütçesi (aylık/12)", "Tahmini düşman değeri P50", "Oran", "Bütçe durumu"],
              rows, numeric=[1, 2, 3],
              caption=f"Makullük bağlamı (yalnızca bilgi): RUS 'national defence' bütçesi, kur {tr_num(ctx['fx']['rub_per_usd'], 3)} "
                      f"RUB/USD ({ctx['fx']['period']})")
    rows = [[f"{w['window']} ay", tr_money(w["official_budget_usd_m"]), tr_money(w["need_p50_usd_m"]),
             tr_pct(w["ratio_need_p50_to_official"]), ", ".join(w["months_using_2026_proxy"]) or "—"]
            for w in oo["per_window"]]
    doc.table(["Pencere", "UKR resmî savunma-güvenlik bütçesi (aylık/12)", "Kendi ihtiyaç P50", "Oran",
               "2026 vekil kullanılan aylar"], rows, numeric=[1, 2, 3],
              caption=f"UKR 2026 savunma ve güvenlik bütçesi {tr_num(oo['annual_bn_usd'], 1)} milyar USD "
                      f"({oo['status']}); 2027 ayları için 2026 vekil olarak kullanılmıştır")

    # ===== 8. Verilen bütçeyle optimal dağılım =====
    doc.h(1, "8. Verilen bütçeyle optimal dağılım")
    doc.p("Doğrusal program: toplam tahsis ≤ bütçe; her kategori için açık, artan cezalı dört banda ayrılır (dışbükey); "
          "kritiklik ağırlığı tehdit payına göre artar; ihtiyacın üzerindeki tahsis (en fazla %25) çok küçük bir "
          "ödülle (ε) değerlendirilir. Gölge değer, bütçe kısıtının dual değeridir (ek 1 milyon USD'nin amaç "
          "fonksiyonundaki azalışı). Bütçe, tabanların toplamından (personel için ihtiyacın %90'ı) küçük olduğunda "
          "tabanlar φ = bütçe / taban toplamı oranında küçültülür (durum: tabanlar gevşetildi); bu durumda bütçe "
          f"kısıtının dual değeri bütçenin marjinal değerini göstermez ve gölge değer {SHADOW_UNDEFINED} olarak "
          "verilir (CSV'de boş/NaN).")
    shown = [r for r in runs if r["window"] == 3 and r["fraction"] is not None]
    shown = sorted(shown, key=lambda r: (r["scenario"], r["fraction"]))
    users = [r for r in runs if r["fraction"] is None]
    for r in shown + users:
        sm = r["summary"]
        title = (f"3 ay, {r['scenario'].upper()}, bütçe = {tr_num(r['fraction'], 1)} × ihtiyaç = {tr_money(r['budget'])}"
                 if r["fraction"] is not None else
                 f"Kullanıcı bütçesi: {r['window']} ay, {r['scenario'].upper()}, bütçe = {tr_money(r['budget'])}")
        rows = [[x.name_tr, tr_num(x.need_usd_m, 1), tr_num(x.allocation_usd_m, 1), tr_pct(x.coverage, 1),
                 tr_num(x.shortfall_usd_m, 1), tr_num(x.surplus_usd_m, 1), tr_num(x.criticality, 3),
                 tr_pct(x.floor, 0), DURUM.get(x.status, x.status) if x.status != "active" else "aktif"]
                for x in r["alloc"].itertuples(index=False)]
        doc.table(["Kategori", "İhtiyaç", "Tahsis", "Karşılama", "Açık", "Fazla", "Kritiklik", "Taban", "Durum"], rows,
                  numeric=list(range(1, 8)),
                  caption=f"{title} — durum: {DURUM.get(sm['status'], sm['status'])}, φ = {tr_num(sm['phi'], 3)}, "
                          f"toplam açık {tr_money(sm['total_shortfall_usd_m'])}, dağıtılmayan "
                          f"{tr_money(sm['unallocated_usd_m'])}, gölge değer "
                          f"{tr_shadow(sm['shadow_value_per_usd_m'], sm['status'], 3)}")
    if not users:
        doc.p("Kullanıcı bütçesi verilmedi (python -I -m sbai all --budget-usd-m B veya optimize komutuyla "
              "eklenebilir).")
    doc.fig("fig4_dagilim_W3_p50.png", F["fig4_dagilim_W3_p50.png"],
            "Şekil 4 – İhtiyaç ve optimal tahsis (3 ay, P50, bütçe = 0,8 × ihtiyaç)")
    doc.fig("fig5_tarama_acik.png", F["fig5_tarama_acik.png"],
            "Şekil 5 – Bütçe taraması: bütçe/ihtiyaç oranına göre toplam açık (3 ay, P50 ve P90)")
    doc.fig("fig6_tarama_karsilama.png", F["fig6_tarama_karsilama.png"],
            "Şekil 6 – Bütçe taraması: kategori bazında karşılama oranı (3 ay, P50); yatay çizgi = %100")
    sw = d["sweep"]
    sw3 = sw[(sw["window"] == 3) & (sw["scenario"] == "p50")].sort_values("fraction")
    rows = [[tr_num(r.fraction, 1), tr_num(r.budget_usd_m, 1), tr_num(r.total_shortfall_usd_m, 1),
             tr_num(r.objective, 1)] for r in sw3.itertuples(index=False)]
    doc.table(["Bütçe / ihtiyaç", "Bütçe", "Toplam açık", "Amaç değeri"], rows, numeric=[0, 1, 2, 3],
              caption="Bütçe taraması tablosu (3 ay, P50; milyon USD)")

    # ===== 9. Varsayımlar ve sınırlılıklar =====
    doc.h(1, "9. Varsayımlar ve sınırlılıklar")
    uav = {sd: panel[panel["series_id"] == f"oryx:{sd}:uav"] for sd in ("RU", "UA")}
    Wmax = max(windows)
    ue = need[(need["window"] == Wmax) & (need["scenario"] == "p50") & (need["category_id"] == "uas_ew")].iloc[0]
    uav_note = (f"Seri başlangıç düzeltmelerinden sonra Oryx'in muharebe İHA'sı sayıları çok küçüktür (RU: "
                f"{len(uav['RU'])} ayda toplam {tr_num(uav['RU']['value'].sum())} adet, UA: {len(uav['UA'])} ayda "
                f"toplam {tr_num(uav['UA']['value'].sum())} adet). Bu nedenle kendi İHA ikame ihtiyacı ≈ 0'dır ve "
                f"'{names['uas_ew']}' bütçesi neredeyse tamamen tehdit tarafından gelir ({Wmax} ay, P50: ikame "
                f"{tr_money(ue['replacement_usd_m'])}, tehdit {tr_money(ue['threat_usd_m'])}).")
    # SPEC §17.7b (rev. 4b): the vehicles row of threat_map is a policy assumption; described from the mappings in use
    tv = settings.mappings["threat_map"].get("vehicles") or {}
    lg = need[(need["window"] == Wmax) & (need["scenario"] == "p50") & (need["category_id"] == "logistics")].iloc[0]
    threat_note = ("threat_map (düşman kategorisi → kendi yetenek alanı eşlemesi) ve κ politika varsayımlarıdır. "
                   "Eşleme revizyonu (rev. 4b): düşmanın araç kayıpları ('vehicles') "
                   + ", ".join(f"%{tr_num(100 * w, 0)} '{names[j]}'" for j, w in tv.items())
                   + " olarak eşlenir (araç hareketinin İHA/elektronik harp ve ateş desteğiyle engellenmesi; önceki "
                   f"sürümde tamamı '{names['logistics']}' kategorisine gidiyordu). ")
    if float(lg["threat_usd_m"]) == 0.0:
        threat_note += (f"Böylece kendi '{names['logistics']}' ihtiyacı yalnızca kendi araç kayıplarımızın "
                        f"ikamesinden gelir ({Wmax} ay, P50: {tr_money(lg['replacement_usd_m'])}).")
    else:
        threat_note += (f"'{names['logistics']}' ihtiyacı ({Wmax} ay, P50): ikame {tr_money(lg['replacement_usd_m'])}, "
                        f"tehdit {tr_money(lg['threat_usd_m'])}.")
    cov_all = float(iv["covered"].mean())
    jumps = sorted(((float(r.ratio), r.series_id) for r in ls.itertuples(index=False)
                    if r.series_id.startswith("gs:") and math.isfinite(r.ratio) and r.ratio > STRONG_UP), reverse=True)
    shift_note = ("2026'daki yapısal değişimler geçmişe dayalı modellerin güvenilirliğini azaltır"
                  + (" (son 6 ayın bir yıl önceki aynı aylara oranı > " + tr_num(STRONG_UP, 1) + " olan GS serileri: "
                     + ", ".join(f"{kat(sid.split(':')[2])} {tr_num(r, 2)}×" for r, sid in jumps) + ")" if jumps else "")
                  + f". Test penceresindeki P10–P90 aralık kapsaması: {tr_pct(cov_all)} (hedef %80"
                  + ("; hedefin altında)." if cov_all < 0.8 else ")."))
    uav_ratio = float(lsx.loc["gs:RU:uav", "ratio"])
    doc.ul([
        "GS rakamları Ukrayna Silahlı Kuvvetleri Genelkurmayı'nın resmî iddialarıdır; bağımsız olarak doğrulanmamıştır "
        "ve muhtemelen abartılıdır.",
        "Oryx yalnızca görsel olarak doğrulanmış kayıpları içerir; bu nedenle bir alt sınırdır ve kaybın gerçekleştiği "
        "tarihi değil belgelenme tarihini yansıtır (toplu güncellemeler aylık akışlarda sıçramalara yol açar).",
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
        "Pencere (1/3/5 ay) ve kategori toplamlarında P10/P90 değerleri komonoton toplanmıştır; bu aralıkları ihtiyatlı "
        "(geniş) yapar ve P10/P90 toplamları olasılıksal olarak tam %10/%90 değildir.",
        "RUS 2027 savunma bütçesi taslaktır; UKR için 2027 aylarında 2026 bütçesi vekil olarak kullanılmıştır. Resmî "
        "bütçe karşılaştırmaları yalnızca makullük bağlamıdır.",
        "Sonuçlar tahmine dayalı ve korelasyoneldir; hiçbir nedensel iddia içermez.",
    ])

    # ===== 10. Nasıl çalıştırılır =====
    doc.h(1, "10. Nasıl çalıştırılır")
    doc.ul([
        "pip install --break-system-packages -e .",
        "python -I -m sbai all [--budget-usd-m B] [--window 3] [--scenario p50] [--latest]",
        "Adım adım: python -I -m sbai fetch → build → backtest → forecast → plan → optimize --window W "
        "--budget-usd-m B [--scenario p50|p90] → report",
        "Testler: python -I -m pytest -q",
        "Çıktılar: outputs/ (CSV, report.html, report.md, figures/, run_summary.json, run.log), data/processed/ "
        "(panel ve kalite raporu).",
    ])

    # ===== run summary =====
    by_h = s2.groupby("h")[["test_mase_selected", "test_mase_naive", "test_mase_ma3"]].mean()
    cov_h = iv.groupby("h")["covered"].agg(["mean", "size"])
    summary = {
        "generated_at_utc": utc_now_iso(), "end_month": end_month, "forecast_months": [month_add(end_month, h)
                                                                                       for h in fc["horizons"]],
        "n_series": q["n_series"], "n_eligible": q["n_eligible"],
        "test_window": {"S": S_month, "definition": "selection: target_month <= S; test: origin >= S; "
                                                    "excluded: origin < S < target_month (SPEC 18.1)",
                        "test_points_per_series_by_h": {str(int(h)): [int(r["min"]), int(r["max"])]
                                                        for h, r in per_series.iterrows()}},
        "test_mase_by_h":[{"h": int(h), "selected": r.test_mase_selected, "naive": r.test_mase_naive,
                            "ma3": r.test_mase_ma3} for h, r in by_h.iterrows()],
        "test_coverage_by_h": [{"h": int(h), "coverage": r["mean"], "n_points": int(r["size"])}
                               for h, r in cov_h.iterrows()],
        "test_upper_p90_coverage_by_h": [{"h": int(h), "coverage": float(v)}
                                         for h, v in iv.groupby("h")["upper"].mean().items()],
        "backtest_value_mape_test": [{"h": int(r.h), "selected": r.mape_selected, "naive": r.mape_naive}
                                     for r in bvt.itertuples(index=False)],
        "enemy_total_value_p50_usd_m": {"gs": {str(W): enemy_tot[W] for W in windows},
                                        "oryx": {str(W): oryx_tot[W] for W in windows}},
        "own_need_usd_m": [{"window": int(W), "scenario": s, "replacement": r["replacement_usd_m"],
                            "threat": r["threat_usd_m"], "need": r["need_usd_m"]} for (W, s), r in need_tot.iterrows()],
        "kappa": kappa,
        "example_allocation": {"window": 3, "scenario": "p50", "fraction": 0.8, "budget_usd_m": main_run["budget"],
                               "status": main_run["summary"]["status"], "phi": main_run["summary"]["phi"],
                               "shadow_value_per_usd_m": main_run["summary"]["shadow_value_per_usd_m"],
                               "total_shortfall_usd_m": main_run["summary"]["total_shortfall_usd_m"],
                               "categories": [{"category_id": x.category_id, "need_usd_m": x.need_usd_m,
                                               "allocation_usd_m": x.allocation_usd_m, "coverage": x.coverage}
                                              for x in main_run["alloc"].itertuples(index=False)]},
        "figures": [n for n, _ in figs],
    }
    return doc, summary, figs


def consumed_files(settings: Settings) -> list[Path]:
    out, proc = settings.path("outputs"), settings.path("processed")
    files = [settings.manifest_path, proc / "quality_report.json", proc / "monthly_panel.csv",
             proc / "partial_month.csv", out / "model_selection.csv", out / "backtest_intervals.csv",
             out / "forecasts_monthly.csv", out / "enemy_spending_forecast.csv", out / "own_loss_forecast.csv",
             out / "backtest_value_summary.csv", out / "budget_need.csv", out / "planner_context.json",
             out / "allocations_summary.csv", out / "budget_sweep.csv"]
    return files + sorted(out.glob("allocation_W*_*_B*.csv"))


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
    write_text(doc.html(meta), out / "report.html")
    write_text(doc.md(meta), out / "report.md")
    write_json(summary, out / "run_summary.json")
    write_step_meta(settings, "report", inputs, file_hashes(
        settings, [out / "report.html", out / "report.md", out / "run_summary.json"] + [fdir / n for n, _ in figs]))
    return summary


def turkish_summary(settings: Settings, elapsed_s: float | None = None, user: tuple | None = None) -> str:
    out = settings.path("outputs")
    s = json.loads((out / "run_summary.json").read_text(encoding="utf-8"))
    e = s["enemy_total_value_p50_usd_m"]["gs"]
    need = {(r["window"], r["scenario"]): r for r in s["own_need_usd_m"]}
    ex = s["example_allocation"]
    lines = ["", "=== sbai özet ===",
             f"Son tam ay: {s['end_month']} · seri sayısı: {s['n_series']} ({s['n_eligible']} tahmine uygun)",
             "Düşman (GS) tahmini değer P50: " + "; ".join(f"{W} ay {tr_money(v)}" for W, v in e.items()),
             "Kendi ihtiyaç P50: " + "; ".join(f"{W} ay {tr_money(need[(int(W), 'p50')]['need'])}" for W in e),
             f"κ = {tr_num(s['kappa'], 6)}",
             f"Örnek dağılım (3 ay, P50, bütçe = 0,8 × ihtiyaç = {tr_money(ex['budget_usd_m'])}): durum "
             f"{DURUM.get(ex['status'], ex['status'])}, toplam açık {tr_money(ex['total_shortfall_usd_m'])}, gölge değer "
             f"{tr_shadow(ex['shadow_value_per_usd_m'], ex['status'], 3)}"]
    if user is not None:
        lines.append(f"Kullanıcı bütçesi: {user[0]} ay, {user[1].upper()}, {tr_money(user[2])} → "
                     f"outputs/allocation_W{user[0]}_{user[1]}_B{round(user[2])}.csv")
    lines.append(f"Rapor: {out / 'report.html'} ve {out / 'report.md'}")
    if elapsed_s is not None:
        lines.append(f"Toplam süre: {tr_num(elapsed_s, 1)} s")
    return "\n".join(lines)
