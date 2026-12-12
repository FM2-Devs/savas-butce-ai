"""İnternetsiz sunum paketi üretir: sunum_paketi/ (USB belleğe kopyalanıp oradan açılır).

    python3 docs/sunum_paketi_olustur.py            # proje kökünden çalıştırın

Ne yapar?
- docs/uml.html'i kopyalar ve içindeki GitHub bağlantılarını paketin içindeki yerel sayfalara çevirir
  (satır bağlantıları da çalışır: ...py.html#L61-L78 o satırları işaretler).
- Projedeki her kod / ayar / tablo dosyası için satır numaralı (kod) veya tablo görünümlü (CSV) bir sayfa üretir.
- Kullanılan ham kaynak dosyaları (GS JSON'ları, Oryx byType dosyası) data/raw'dan pakete ekler.
- BASLA.html giriş sayfasını yazar.

Yalnızca Python standart kütüphanesi gerekir; pygments kuruluysa kodlar renklendirilir.
"""

from __future__ import annotations

import csv
import html
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "sunum_paketi"
FILES_DIR = "dosyalar"
REPO = "https://github.com/FM2-Devs/savas-butce-ai"
GS_REPO = "https://github.com/PetroIvaniuk/2022-ukraine-russia-war-dataset"
ORYX_REPO = "https://github.com/leedrake5/russia-ukraine"
GS_LOCAL = "data/raw/gs_petroivaniuk"          # ham kaynak depoları (python -I -m sbai fetch ile indirilir)
ORYX_LOCAL = "data/raw/oryx_leedrake5"
CSV_MAX_ROWS = 2000                            # daha uzun CSV'lerde ilk 2000 satır gösterilir (tam dosya da pakette)
TEXT_EXT = {".py", ".yaml", ".yml", ".toml", ".json", ".md", ".txt", ".log", ".cfg", ".ini", ""}
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "sunum_paketi", ".venv", "venv"}

esc = html.escape


# ---------------------------------------------------------------------------
# Ortak sayfa iskeleti
# ---------------------------------------------------------------------------

CSS = """
:root{--bg:#FBF7EE;--ink:#1F2937;--mute:#5B6573;--line:#D9D2C3;--card:#fff;--hi:#FFF3B0;--acc:#4C9A52}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Ubuntu,sans-serif}
header{position:sticky;top:0;z-index:5;background:#fff;border-bottom:1px solid var(--line);padding:10px 18px;
display:flex;gap:14px;align-items:center;flex-wrap:wrap}
header h1{font-size:16px;margin:0;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
header .crumb a,header .nav a{color:var(--ink);text-decoration:none}
header .crumb a:hover,header .nav a:hover{text-decoration:underline}
header .nav{margin-left:auto;display:flex;gap:8px}
header .nav a{background:#F3EFE5;border-radius:6px;padding:4px 10px;font-size:13px}
main{padding:14px 18px 40px}
.meta{color:var(--mute);font-size:12.5px;margin:0 0 10px}
table.code{border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:8px;
font:12.5px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;min-width:60%}
table.code td{padding:0 12px;vertical-align:top;white-space:pre}
table.code td.n{color:#9AA1AB;text-align:right;user-select:none;border-right:1px solid var(--line);padding:0 10px}
table.code td.n a{color:inherit;text-decoration:none}
table.code tr.on td{background:var(--hi)}
table.grid{border-collapse:collapse;background:var(--card);font-size:12.5px}
table.grid th,table.grid td{border:1px solid var(--line);padding:3px 8px;white-space:nowrap}
table.grid th{background:#F3EFE5;position:sticky;top:52px}
table.grid td.i{color:#9AA1AB;text-align:right}
ul.dir{list-style:none;padding:0;margin:0;background:var(--card);border:1px solid var(--line);border-radius:8px;
max-width:780px}
ul.dir li{border-bottom:1px solid #EEE8DC;padding:7px 12px}ul.dir li:last-child{border-bottom:0}
ul.dir a{color:var(--ink);text-decoration:none;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
ul.dir a:hover{text-decoration:underline}
.note{background:#FFF8E1;border:1px solid #F0D98A;border-radius:8px;padding:8px 12px;margin:0 0 12px;max-width:900px}
"""

HL_JS = """
(function(){
  function mark(){
    document.querySelectorAll('tr.on').forEach(function(r){r.classList.remove('on')});
    var m = location.hash.match(/^#L(\\d+)(?:-L?(\\d+))?$/); if(!m) return;
    var a = +m[1], b = m[2] ? +m[2] : a, first = null;
    for (var i = a; i <= b; i++){ var r = document.getElementById('L'+i); if(r){ r.classList.add('on'); first = first || r; } }
    if (first) setTimeout(function(){ first.scrollIntoView({block:'center'}); }, 30);
  }
  window.addEventListener('hashchange', mark); mark();
})();
"""


def rel(from_file: str, to_file: str) -> str:
    """Relative URL from one file of the package to another (both relative to OUT)."""
    return os.path.relpath(to_file, os.path.dirname(from_file) or ".").replace(os.sep, "/")


def page(path_in_pkg: str, title: str, body: str, crumbs: list[tuple[str, str]], extra_js: str = "") -> str:
    crumb = " / ".join(f'<a href="{esc(rel(path_in_pkg, h))}">{esc(t)}</a>' if h else esc(t) for t, h in crumbs)
    return f"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><style>{CSS}{PYG_CSS}</style></head>
<body><header><h1>{esc(title)}</h1><span class="crumb">{crumb}</span>
<span class="nav"><a href="{esc(rel(path_in_pkg, 'uml.html'))}#detail">🗺️ Diyagram</a>
<a href="{esc(rel(path_in_pkg, 'BASLA.html'))}">🏠 Başlangıç</a></span></header>
<main>{body}</main>{f'<script>{extra_js}</script>' if extra_js else ''}</body></html>"""


def crumbs_for(src_rel: str) -> list[tuple[str, str]]:
    """Breadcrumb: savas-butce-ai / src / sbai / file (folders link to their index pages)."""
    parts = src_rel.split("/")
    out = [("savas-butce-ai", f"{FILES_DIR}/index.html")]
    for k in range(1, len(parts)):
        out.append((parts[k - 1], f"{FILES_DIR}/{'/'.join(parts[:k])}/index.html"))
    out.append((parts[-1], ""))
    return out


# ---------------------------------------------------------------------------
# Kod / metin sayfası (satır numaralı, #L61-L78 vurgusu)
# ---------------------------------------------------------------------------

try:
    from pygments import lex
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import TextLexer, get_lexer_for_filename
    from pygments.token import STANDARD_TYPES
    PYG_CSS = HtmlFormatter(style="friendly").get_style_defs("table.code")
except ImportError:  # pygments yoksa renksiz
    lex = None
    PYG_CSS = ""


def highlighted_lines(text: str, filename: str) -> list[str]:
    if lex is None:
        return [esc(x) for x in text.split("\n")]
    try:
        lexer = get_lexer_for_filename(filename, stripnl=False, ensurenl=False)
    except Exception:
        lexer = TextLexer(stripnl=False, ensurenl=False)
    lines, cur = [], []
    for ttype, value in lex(text, lexer):
        cls = ""
        t = ttype
        while t not in STANDARD_TYPES:
            t = t.parent
        cls = STANDARD_TYPES.get(t, "")
        pieces = value.split("\n")
        for k, piece in enumerate(pieces):
            if k:
                lines.append("".join(cur)); cur = []
            if piece:
                cur.append(f'<span class="{cls}">{esc(piece)}</span>' if cls else esc(piece))
    lines.append("".join(cur))
    return lines


def code_page(src: Path, src_rel: str, pkg_path: str, crumbs: list | None = None) -> str:
    text = src.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    if text.endswith("\n"):
        text = text[:-1]
    lines = highlighted_lines(text, src.name)
    rows = "\n".join(f'<tr id="L{i}"><td class="n"><a href="#L{i}">{i}</a></td><td>{ln or " "}</td></tr>'
                     for i, ln in enumerate(lines, 1))
    body = (f'<p class="meta">{len(lines)} satır · {src.stat().st_size / 1024:.1f} KB · satır numarasına tıklayınca '
            f'o satırın bağlantısı adres çubuğuna gelir</p><table class="code">{rows}</table>')
    return page(pkg_path, src_rel, body, crumbs or crumbs_for(src_rel), HL_JS)


# ---------------------------------------------------------------------------
# CSV sayfası (tablo görünümü)
# ---------------------------------------------------------------------------

def csv_page(src: Path, src_rel: str, pkg_path: str, raw_copy: str, crumbs: list | None = None) -> str:
    with src.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    head, data = (rows[0], rows[1:]) if rows else ([], [])
    shown = data[:CSV_MAX_ROWS]
    th = "".join(f"<th>{esc(c)}</th>" for c in head)
    tr = "\n".join("<tr><td class=\"i\">%d</td>%s</tr>" % (i, "".join(f"<td>{esc(c)}</td>" for c in r))
                   for i, r in enumerate(shown, 1))
    note = (f'<div class="note">Dosya {len(data)} satır; burada ilk {CSV_MAX_ROWS} satır gösteriliyor. '
            f'Tamamı: <a href="{esc(rel(pkg_path, raw_copy))}">ham CSV dosyası</a>.</div>'
            if len(data) > CSV_MAX_ROWS else "")
    body = (f'<p class="meta">{len(data)} satır · {len(head)} sütun · '
            f'<a href="{esc(rel(pkg_path, raw_copy))}">ham CSV dosyası</a></p>{note}'
            f'<table class="grid"><thead><tr><th>#</th>{th}</tr></thead><tbody>{tr}</tbody></table>')
    return page(pkg_path, src_rel, body, crumbs or crumbs_for(src_rel))


# ---------------------------------------------------------------------------
# Dosya toplama
# ---------------------------------------------------------------------------

def project_files() -> list[str]:
    """Git'in izlediği dosyalar (git yoksa klasör taraması); uml.html ve bu betik hariç değil, hepsi."""
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files"], check=True, capture_output=True, text=True,
                             timeout=30).stdout.split("\n")
        files = [f for f in out if f and (ROOT / f).is_file()]
    except (OSError, subprocess.SubprocessError):
        files = []
        for dp, dns, fns in os.walk(ROOT):
            dns[:] = [d for d in dns if d not in SKIP_DIRS and not d.startswith(".")]
            rel_dp = Path(dp).relative_to(ROOT)
            if rel_dp.parts[:2] in (("data", "raw"),):
                continue
            files += [(rel_dp / fn).as_posix() for fn in fns]
    return sorted(set(files))


def raw_source_files() -> dict[str, str]:
    """{GitHub URL yolu: yerel yol} — uml.html'in bağlandığı ham kaynak dosyalar (data/raw altında varsa)."""
    out = {}
    gs = ROOT / GS_LOCAL / "data"
    if gs.is_dir():
        for p in sorted(gs.glob("*.json")):
            out[f"gs/{p.name}"] = p.relative_to(ROOT).as_posix()
    oryx = ROOT / ORYX_LOCAL / "data" / "byType"
    if oryx.is_dir():
        files = sorted(oryx.glob("*.csv"))
        if files:
            out[f"oryx/{files[-1].name}"] = files[-1].relative_to(ROOT).as_posix()   # yalnızca en son anlık görüntü
    return out


def build_file_pages(files: list[str]) -> set[str]:
    """Her dosya için dosyalar/<yol>.html (veya kopya) üretir; üretilen paket yollarını döndürür."""
    made = set()
    for f in files:
        if f == "docs/uml.html":                       # the package's own uml.html is the localized copy
            continue
        src = ROOT / f
        ext = src.suffix.lower()
        pkg_raw = f"{FILES_DIR}/{f}"
        (OUT / pkg_raw).parent.mkdir(parents=True, exist_ok=True)
        if ext in (".png", ".jpg", ".jpeg", ".svg", ".pdf", ".html"):
            shutil.copy2(src, OUT / pkg_raw)
            made.add(pkg_raw)
            continue
        if ext == ".csv":
            shutil.copy2(src, OUT / pkg_raw)
            (OUT / (pkg_raw + ".html")).write_text(csv_page(src, f, pkg_raw + ".html", pkg_raw), encoding="utf-8")
        elif ext in TEXT_EXT or src.name.startswith("."):
            (OUT / (pkg_raw + ".html")).write_text(code_page(src, f, pkg_raw + ".html"), encoding="utf-8")
        else:
            shutil.copy2(src, OUT / pkg_raw)
            made.add(pkg_raw)
            continue
        made.add(pkg_raw + ".html")
    return made


def build_dir_pages(files: list[str]) -> None:
    """Her klasör için dosyalar/<klasör>/index.html listesi."""
    dirs: dict[str, set[tuple[str, bool]]] = {}
    for f in files:
        parts = f.split("/")
        for k in range(len(parts)):
            parent = "/".join(parts[:k])
            dirs.setdefault(parent, set()).add((parts[k], k < len(parts) - 1))
    for d, entries in dirs.items():
        pkg = f"{FILES_DIR}/{d}/index.html" if d else f"{FILES_DIR}/index.html"
        items = []
        for name, is_dir in sorted(entries, key=lambda e: (not e[1], e[0].lower())):
            full = f"{d}/{name}" if d else name
            if is_dir:
                target, icon = f"{FILES_DIR}/{full}/index.html", "📁"
            elif full == "docs/uml.html":
                target, icon = "uml.html", "🗺️"
            else:
                ext = Path(name).suffix.lower()
                plain = ext in (".png", ".jpg", ".jpeg", ".svg", ".pdf", ".html")
                target = f"{FILES_DIR}/{full}" + ("" if plain else ".html")
                if not (OUT / target).exists():
                    target = f"{FILES_DIR}/{full}"
                icon = {".py": "🐍", ".csv": "📊", ".png": "🖼️", ".md": "📝", ".html": "🌐"}.get(ext, "📄")
            items.append(f'<li>{icon} <a href="{esc(rel(pkg, target))}">{esc(name)}{"/" if is_dir else ""}</a></li>')
        title = (d or "savas-butce-ai") + "/"
        cr = crumbs_for(d)[:-1] + [(d.split("/")[-1] + "/", "")] if d else [("savas-butce-ai/", "")]
        (OUT / pkg).parent.mkdir(parents=True, exist_ok=True)
        (OUT / pkg).write_text(page(pkg, title, f'<ul class="dir">{"".join(items)}</ul>', cr), encoding="utf-8")


# ---------------------------------------------------------------------------
# uml.html bağlantılarını yerele çevirme
# ---------------------------------------------------------------------------

def localize_uml(raw_map: dict[str, str]) -> tuple[str, list[str]]:
    s = (ROOT / "docs" / "uml.html").read_text(encoding="utf-8")
    missing: list[str] = []

    def file_target(path: str) -> str:
        ext = Path(path).suffix.lower()
        plain = ext in (".png", ".jpg", ".jpeg", ".svg", ".pdf", ".html")
        t = f"{FILES_DIR}/{path}" + ("" if plain else ".html")
        if path == "docs/uml.html":
            return "uml.html"                          # the localized diagram itself (written after this step)
        if not (OUT / t).exists():
            missing.append(path)
        return t

    def repl_repo(m: re.Match) -> str:
        kind, path, frag = m.group(1), m.group(2) or "", m.group(3) or ""
        if not kind:                                   # depo kökü
            return f"{FILES_DIR}/index.html"
        if kind == "tree":
            return f"{FILES_DIR}/{path}/index.html" if path else f"{FILES_DIR}/index.html"
        return file_target(path) + frag

    s = re.sub(re.escape(REPO) + r"(?:/(blob|tree)/main/?([^\"'#\s<>\\]*))?(#[^\"'\s<>\\]*)?(?=[\"'\s<>\\])",
               repl_repo, s)

    def repl_src(prefix: str, local_dir: str):
        def f(m: re.Match) -> str:
            kind, path = m.group(1), m.group(2)
            name = path.rsplit("/", 1)[-1]
            key = f"{prefix}/{name}"
            if kind == "blob":
                if key in raw_map:
                    return f"{FILES_DIR}/kaynak_veri/{key}.html"
                missing.append(m.group(0)); return m.group(0)
            return f"{FILES_DIR}/kaynak_veri/{prefix}/index.html"
        return f
    s = re.sub(re.escape(GS_REPO) + r"/(blob|tree)/[0-9a-f]{40}/([^\"'\s<>\\]*)", repl_src("gs", GS_LOCAL), s)
    s = re.sub(re.escape(ORYX_REPO) + r"/(blob|tree)/[0-9a-f]{40}/([^\"'\s<>\\]*)", repl_src("oryx", ORYX_LOCAL), s)
    return s, missing


def build_raw_pages(raw_map: dict[str, str]) -> None:
    for key, local in raw_map.items():
        src = ROOT / local
        pkg = f"{FILES_DIR}/kaynak_veri/{key}.html"
        (OUT / pkg).parent.mkdir(parents=True, exist_ok=True)
        prefix, name = key.split("/", 1)
        cr = [("savas-butce-ai", f"{FILES_DIR}/index.html"), ("kaynak_veri", ""),
              (prefix, f"{FILES_DIR}/kaynak_veri/{prefix}/index.html"), (name, "")]
        if src.suffix == ".csv":
            shutil.copy2(src, OUT / f"{FILES_DIR}/kaynak_veri/{key}")
            (OUT / pkg).write_text(csv_page(src, local, pkg, f"{FILES_DIR}/kaynak_veri/{key}", cr), encoding="utf-8")
        else:
            (OUT / pkg).write_text(code_page(src, local, pkg, cr), encoding="utf-8")
    for prefix, label in (("gs", "Ukrayna Genelkurmayı (GS) ham JSON dosyaları"),
                          ("oryx", "Oryx byType — en son günlük anlık görüntü")):
        keys = sorted(k for k in raw_map if k.startswith(prefix + "/"))
        if not keys:
            continue
        pkg = f"{FILES_DIR}/kaynak_veri/{prefix}/index.html"
        items = "".join(f'<li>📄 <a href="{esc(rel(pkg, f"{FILES_DIR}/kaynak_veri/{k}.html"))}">{esc(k.split("/")[1])}'
                        f'</a> <span class="meta">({esc(raw_map[k])})</span></li>' for k in keys)
        note = ('<div class="note">Pakete yalnızca diyagramda bağlantısı olan son günün dosyası konuldu; tüm 1 700+ '
                'günlük dosya data/raw/oryx_leedrake5/data/byType/ klasöründe.</div>' if prefix == "oryx" else "")
        (OUT / pkg).write_text(page(pkg, label, note + f'<ul class="dir">{items}</ul>',
                                    [("savas-butce-ai", f"{FILES_DIR}/index.html"), ("kaynak_veri", ""),
                                     (prefix, "")]), encoding="utf-8")


# ---------------------------------------------------------------------------
# BASLA.html
# ---------------------------------------------------------------------------

def start_page(commit: str) -> str:
    btn = lambda href, icon, title, sub: (f'<a class="b" href="{esc(href)}"><span class="i">{icon}</span>'
                                          f'<b>{esc(title)}</b><small>{esc(sub)}</small></a>')
    return f"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sunum paketi — Savaş Verilerinden Savunma Bütçesi</title>
<style>{CSS}
.wrap{{max-width:1000px;margin:40px auto;padding:0 20px}}
h1{{font-size:28px;margin:0 0 6px}} .sub{{color:var(--mute);margin:0 0 28px}}
.grid4{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}}
a.b{{display:flex;flex-direction:column;gap:6px;background:#fff;border:1px solid var(--line);border-radius:14px;
padding:22px 20px;color:var(--ink);text-decoration:none;box-shadow:0 1px 3px rgba(0,0,0,.05);transition:.15s}}
a.b:hover{{transform:translateY(-2px);box-shadow:0 6px 18px rgba(0,0,0,.08)}}
a.b .i{{font-size:34px}} a.b b{{font-size:17px}} a.b small{{color:var(--mute);font-size:13px}}
.foot{{margin-top:30px;color:var(--mute);font-size:12.5px}}
</style></head><body><div class="wrap">
<h1>Savaş Verilerinden Savunma Bütçesi</h1>
<p class="sub">Yapay zekâ dersi sunum paketi</p>
<div class="grid4">
{btn("uml.html#detail", "🗺️", "Ayrıntılı şema", "Kaynaklardan bütçe ihtiyacına veri akışı")}
{btn("uml.html#models", "🧠", "Modeller", "Naive · ETS · LightGBM")}
{btn("uml.html#tree", "📁", "Klasör yapısı", "Projedeki klasörler ve dosyalar")}
{btn(f"{FILES_DIR}/outputs/rapor.html", "📄", "Rapor", "Türkçe sonuç raporu")}
{btn(f"{FILES_DIR}/index.html", "🗂️", "Proje dosyaları", "Kodlar ve tablolar (yerel kopya)")}
{btn(f"{FILES_DIR}/config/default.yaml.html#L57-L72", "⚙️", "LightGBM parametreleri", "config/default.yaml · satır 57–72")}
</div>
<p class="foot">Paket oluşturma: {datetime.now():%d.%m.%Y %H:%M} · commit {esc(commit)} ·
Paketi güncellemek için proje kökünde: <code>python3 docs/sunum_paketi_olustur.py</code></p>
</div></body></html>"""


# ---------------------------------------------------------------------------

def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    files = project_files()
    build_file_pages(files)
    build_dir_pages(files)
    raw_map = raw_source_files()
    build_raw_pages(raw_map)
    uml, missing = localize_uml(raw_map)
    (OUT / "uml.html").write_text(uml, encoding="utf-8")
    try:
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], check=True,
                                capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = "?"
    (OUT / "BASLA.html").write_text(start_page(commit), encoding="utf-8")
    left = sorted(set(re.findall(re.escape(REPO) + r"[^\"'\s<>\\]*", uml)))
    n = sum(1 for _ in OUT.rglob("*") if _.is_file())
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()) / 1e6
    print(f"sunum_paketi/: {n} dosya, {size:.1f} MB; ham kaynak dosyası: {len(raw_map)}")
    if missing:
        print("UYARI — yerel kopyası olmayan bağlantılar:", *sorted(set(missing)), sep="\n  ")
    if left:
        print("UYARI — yerele çevrilmemiş proje bağlantıları:", *left, sep="\n  ")
    if not raw_map:
        print("Not: data/raw boş; GS/Oryx ham dosya bağlantıları GitHub'a gider (önce `python -I -m sbai fetch`).")
    print(f"Açmak için: {OUT / 'BASLA.html'}")
    return 1 if (missing or left) else 0


if __name__ == "__main__":
    sys.exit(main())
