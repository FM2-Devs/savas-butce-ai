"""Sunum sitesini üretir: sunum/index.html (tek dosya, internetsiz açılır).

Çalıştırma (proje kökünden):  python sunum/olustur.py
Sayılar sonuclar/ altındaki CSV dosyalarından, kodlar kaynak/ altından okunur. Elle sayı yazılmaz.
"""
import ast
import html
import io
import json
import keyword
import sys
import tokenize
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from kaynak.butce import BUTCE_KALEMLERI, kappa  # noqa: E402
from kaynak.modeller import IZGARALAR, MODEL_ADLARI  # noqa: E402
from kaynak.ozellikler import OZELLIKLER, ozellik_tablosu  # noqa: E402
from kaynak.veri import panel_oku  # noqa: E402

GITHUB = "https://github.com/FM2-Devs/savas-butce-ai/blob/main/"
S = KOK / "sonuclar"
KALEM_AD = {"personel": "Personel", "tank": "Tank", "zirhli": "Zırhlı araç", "topcu": "Topçu", "roketatar": "Roketatar",
            "hava_savunma": "Hava savunma", "ucak": "Uçak", "helikopter": "Helikopter", "iha": "İHA",
            "seyir_fuzesi": "Seyir füzesi", "deniz": "Deniz", "arac": "Lojistik araç", "ozel": "Özel teçhizat"}
TUM_AD = {**MODEL_ADLARI, "mlp": "MLP (derin ağ)", "lstm": "LSTM (derin ağ)"}
e = html.escape


def tr(x, ond=1):
    return f"{x:,.{ond}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def yuzde(x, ond=1):
    return "%" + tr(x * 100, ond)


# ---------------------------------------------------------------- kod renklendirme ve parçalar
def renklendir(metin):
    satirlar = metin.split("\n")
    sinif = [[""] * len(s) for s in satirlar]
    try:
        tokenler = list(tokenize.generate_tokens(io.StringIO(metin).readline))
    except (tokenize.TokenError, IndentationError):
        tokenler = []
    for i, t in enumerate(tokenler):
        k = ""
        if t.type == tokenize.COMMENT:
            k = "c"
        elif t.type == tokenize.STRING or t.type in (getattr(tokenize, "FSTRING_START", -9), getattr(tokenize, "FSTRING_MIDDLE", -9), getattr(tokenize, "FSTRING_END", -9)):
            k = "s"
        elif t.type == tokenize.NUMBER:
            k = "n"
        elif t.type == tokenize.NAME and keyword.iskeyword(t.string):
            k = "k"
        elif t.type == tokenize.NAME and i and tokenler[i - 1].string in ("def", "class"):
            k = "f"
        if not k:
            continue
        (r1, c1), (r2, c2) = t.start, t.end
        for r in range(r1, r2 + 1):
            a = c1 if r == r1 else 0
            b = c2 if r == r2 else len(satirlar[r - 1])
            for c in range(a, min(b, len(sinif[r - 1]))):
                sinif[r - 1][c] = k
    cikti = []
    for s, kl in zip(satirlar, sinif):
        parca, i = [], 0
        while i < len(s):
            j = i
            while j < len(s) and kl[j] == kl[i]:
                j += 1
            parca.append(f'<span class="{kl[i]}">{e(s[i:j])}</span>' if kl[i] else e(s[i:j]))
            i = j
        cikti.append("".join(parca))
    return cikti


def islev_araligi(dosya, ad):
    agac = ast.parse((KOK / dosya).read_text(encoding="utf-8"))
    for d in ast.walk(agac):
        if isinstance(d, (ast.FunctionDef, ast.ClassDef, ast.Assign)) and (
                getattr(d, "name", None) == ad or (isinstance(d, ast.Assign) and any(getattr(h, "id", "") == ad for h in d.targets))):
            bas = min([d.lineno] + [x.lineno for x in getattr(d, "decorator_list", [])])
            return bas, d.end_lineno
    raise KeyError(f"{dosya}: {ad}")


def parca(dosya, ad, adimlar):
    """Bir işlevin kodu + adım adım açıklamalar. adimlar: [(satırda geçen metin, açıklama), ...]"""
    bas, son = islev_araligi(dosya, ad)
    satirlar = (KOK / dosya).read_text(encoding="utf-8").split("\n")
    renkli = renklendir("\n".join(satirlar))
    isaret = {}
    for i, (metin, _) in enumerate(adimlar):
        bul = [n for n in range(bas, son + 1) if metin in satirlar[n - 1]]
        if not bul:
            raise KeyError(f"{dosya}:{ad}: '{metin}' bulunamadı")
        isaret.setdefault(bul[0], i)
    kod = "".join(
        f'<div class="sat{" ac" if n in isaret else ""}"{f" data-i={isaret[n]}" if n in isaret else ""}>'
        f'<span class="im">{f"<b>{isaret[n] + 1}</b>" if n in isaret else ""}</span><span class="no">{n}</span>'
        f'<code>{renkli[n - 1] or " "}</code></div>' for n in range(bas, son + 1))
    aciklama = "".join(f'<li data-i="{i}"><b>{i + 1}</b><span>{e(a)}</span></li>' for i, (_, a) in enumerate(adimlar))
    return (f'<figure class="parca"><figcaption><a href="{GITHUB}{dosya}#L{bas}-L{son}" target="_blank" rel="noopener">'
            f'{dosya}:{bas}-{son}</a><span class="araclar"><button class="dugme adim">Adım adım çalıştır</button>'
            f'<a class="dugme" href="{GITHUB}{dosya}#L{bas}-L{son}" target="_blank" rel="noopener">GitHub\'da aç</a></span>'
            f'</figcaption><div class="parca-govde"><div class="kod">{kod}</div><ol class="adimlar">{aciklama}</ol></div></figure>')


# ---------------------------------------------------------------- grafikler (SVG)
def cubuk(satirlar, vurgu=None, bicim=yuzde, en=640, renk="#0071e3", ust=None):
    """Yatay çubuk grafik. satirlar: [(etiket, değer, alt_not)]"""
    ust = ust or max(v for _, v, _ in satirlar) * 1.12
    sol, h, ara = 190, 26, 12
    y = 8
    parcalar = []
    for et, v, alt in satirlar:
        w = (en - sol - 90) * v / ust
        r = "#ff7a00" if et == vurgu else renk
        op = "1" if (vurgu is None or et == vurgu) else ".45"
        parcalar.append(f'<text x="{sol - 12}" y="{y + h * .68}" class="g-et" text-anchor="end">{e(et)}</text>'
                        f'<rect x="{sol}" y="{y}" width="{max(w, 2):.1f}" height="{h}" rx="5" fill="{r}" opacity="{op}"/>'
                        f'<text x="{sol + w + 8:.1f}" y="{y + h * .68}" class="g-deger">{bicim(v)}</text>'
                        + (f'<text x="{sol + w + 8:.1f}" y="{y + h + 12}" class="g-not">{e(alt)}</text>' if alt else ""))
        y += h + ara + (10 if alt else 0)
    return f'<svg viewBox="0 0 {en} {y + 4}" class="svg" role="img">{"".join(parcalar)}</svg>'


def cizgi(seriler, etiketler, en=640, boy=260, bicim=yuzde, renkler=None, ymin=0):
    """Çizgi grafik. seriler: {ad: [değerler]}"""
    renkler = renkler or ["#0071e3", "#ff7a00", "#34c759", "#af52de", "#8e8e93", "#ff2d55"]
    sol, alt, ust_bosluk, sag = 56, 30, 14, 20
    tum = [v for s in seriler.values() for v in s if v == v]
    ymax = max(tum) * 1.08
    n = len(etiketler)
    X = lambda i: sol + (en - sol - sag) * (i / max(n - 1, 1))  # noqa: E731
    Y = lambda v: ust_bosluk + (boy - ust_bosluk - alt) * (1 - (v - ymin) / (ymax - ymin))  # noqa: E731
    p = []
    for k in range(5):
        v = ymin + (ymax - ymin) * k / 4
        p.append(f'<line x1="{sol}" x2="{en - sag}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="g-izgara"/>'
                 f'<text x="{sol - 8}" y="{Y(v) + 4:.1f}" text-anchor="end" class="g-not">{bicim(v)}</text>')
    adim = max(1, n // 8)
    for i, et in enumerate(etiketler):
        if i % adim == 0 or i == n - 1:
            p.append(f'<text x="{X(i):.1f}" y="{boy - 8}" text-anchor="middle" class="g-not">{e(str(et))}</text>')
    for j, (ad, s) in enumerate(seriler.items()):
        r = renkler[j % len(renkler)]
        nok = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(s) if v == v)
        p.append(f'<polyline points="{nok}" fill="none" stroke="{r}" stroke-width="2.2"/>')
        if n <= 12:
            p += [f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="3.5" fill="{r}"/>' for i, v in enumerate(s) if v == v]
    lejant = "".join(f'<span><i style="background:{renkler[j % len(renkler)]}"></i>{e(ad)}</span>' for j, ad in enumerate(seriler))
    return f'<svg viewBox="0 0 {en} {boy}" class="svg" role="img">{"".join(p)}</svg><div class="lejant">{lejant}</div>'


# ---------------------------------------------------------------- yardımcı HTML
def kart(baslik, govde, sinif=""):
    return f'<div class="kart {sinif}"><h4>{baslik}</h4>{govde}</div>'


def sayi(deger, etiket):
    return f'<div class="kart sayi"><b>{deger}</b><span>{etiket}</span></div>'


def maddeler(*m):
    return '<ul class="maddeler">' + "".join(f"<li>{x}</li>" for x in m) + "</ul>"


def dugmeler(bolum, kod=None, defter=None, ayrinti=None):
    d = []
    if kod:
        d.append(f'<button class="dugme" data-pen="k-{bolum}">Kodu göster</button>')
    if ayrinti:
        d.append(f'<button class="dugme" data-pen="a-{bolum}">Ayrıntı</button>')
    if defter:
        d.append(f'<a class="dugme" href="{GITHUB}defterler/{defter}" target="_blank" rel="noopener">Defteri aç ({defter[:2]})</a>')
    pen = ""
    if kod:
        pen += f'<div class="pen-ic" id="k-{bolum}" data-baslik="{e(kod[0])}" hidden>{kod[1]}</div>'
    if ayrinti:
        pen += f'<div class="pen-ic" id="a-{bolum}" data-baslik="{e(ayrinti[0])}" hidden>{ayrinti[1]}</div>'
    return f'<div class="dugmeler">{"".join(d)}</div>{pen}'


def tablo_html(df, sayisal=()):
    bas = "".join(f"<th>{e(str(c))}</th>" for c in df.columns)
    gov = "".join("<tr>" + "".join(f'<td class="{"sag" if c in sayisal else ""}">{e(str(v))}</td>' for c, v in r.items()) + "</tr>"
                  for _, r in df.iterrows())
    return f'<div class="tablo-kap"><table><thead><tr>{bas}</tr></thead><tbody>{gov}</tbody></table></div>'


def bolum(no, kimlik, ad, iddia, icerik, sinif=""):
    return (f'<section class="bolum {sinif}" id="{kimlik}" data-ad="{e(ad)}"><div class="kapsayici">'
            f'<div class="etiket"><i>{no}</i>{e(ad)}</div><h2 class="iddia">{iddia}</h2>{icerik}</div></section>')


# ---------------------------------------------------------------- bölümler
def bolumler():
    panel = panel_oku()
    k = pd.read_csv(S / "model_karsilastirma.csv").set_index("model")
    d = pd.read_csv(S / "derin" / "ozet.csv").set_index("model")
    tohum = pd.read_csv(S / "derin" / "tohum.csv")
    egri = pd.read_csv(S / "derin" / "ogrenme_egrisi.csv")
    butce = pd.read_csv(S / "butce_ihtiyaci.csv")
    secilen = butce["model"].iloc[0]
    ay_sayisi = panel["ay"].nunique()
    ru, ua = (panel[panel["taraf"] == t]["seri"].nunique() for t in ("RU", "UA"))
    out = []

    # 1 Giriş
    out.append(bolum(1, "s1", "Giriş", "Savaş kayıplarından 1-5 ay sonrasını tahmin edip Ukrayna'nın bütçe ihtiyacını hesaplıyoruz.",
        '<div class="izgara3">'
        + kart("Hangi model en iyi?", "<p>Bir istatistik yöntemi (ETS) ve üç makine öğrenmesi modeli aynı koşullarda yarışır.</p><a href='#s7'>Bölüm 7</a>")
        + kart("Ayarlar nasıl seçildi?", "<p>Her modelin hiperparametreleri, test aylarını görmeden ızgara aramasıyla seçildi.</p><a href='#s6'>Bölüm 6</a>")
        + kart("Derin öğrenme işe yarar mı?", "<p>MLP ve LSTM'i de denedik: bu kadar küçük veride en iyi ağaç modelini geçemediler.</p><a href='#s8'>Bölüm 8</a>")
        + f'</div><p class="dipnot">{ru + ua} seri, {ay_sayisi} ay ({panel["ay"].min()} - {panel["ay"].max()}), 4 + 2 model. '
          'Eğitim amaçlıdır; sayılar resmî iddialara ve açık kaynaklara dayanır.</p>', "orta"))

    # 2 Veri
    genis = panel.pivot(index="ay", columns="seri", values="deger")
    iha = genis["gs:RU:iha"] / 1000
    per = genis["gs:RU:personel"] / 1000
    zir = genis["oryx:UA:zirhli"]
    grafik = cizgi({"Rusya İHA (bin)": iha.tolist(), "Rusya personel (bin)": per.tolist()}, list(genis.index), bicim=lambda v: tr(v, 0))
    out.append(bolum(2, "s2", "Veri", f"{ru + ua} seri, {ay_sayisi} ay: Rusya'nın kayıpları Genelkurmay'dan, Ukrayna'nınki Oryx'ten.",
        '<div class="iki"><div class="kart"><h4>Aylık kayıp (bin adet)</h4>' + grafik +
        '<p class="dipnot">2025 sonrası İHA sayısındaki patlama, modellerin en zorlandığı yer.</p></div><div class="sayilar">'
        + sayi(ru, "Rusya serisi (Genelkurmay iddiası)") + sayi(ua, "Ukrayna serisi (Oryx, fotoğrafla doğrulanmış)")
        + sayi(ay_sayisi, "ay (Mart 2022 - Ekim 2026)") + sayi(tr(len(panel), 0), "satır (seri x ay)") + "</div></div>"
        + maddeler("Ham veriler iki GitHub deposundan sabit sürümle indirilir; günlük toplamlar ay sonu farkıyla aylık kayba çevrilir.",
                   "Genelkurmay rakamları resmî iddiadır, abartılı olabilir; Oryx yalnızca fotoğraflı kayıpları sayar (alt sınır).",
                   f"Ukrayna'da ayda ortalama {tr(zir.mean(), 0)} zırhlı araç kaybı var; Rusya tarafında aynı kalem ayda {tr(genis['gs:RU:zirhli'].mean(), 0)} (iddia).")
        + dugmeler("veri", kod=("Veri hazırlama: günlük toplamdan aylık kayba", parca("kaynak/veri.py", "aylik_akis", [
              ("ay_sonu = pd.DataFrame", "Her ay sonu için o güne en fazla 3 gün önceki son kayıt alınır (toplam kayıp)."),
              ("akis = ay_sonu.diff()", "Aylık kayıp = bu ay sonu toplamı - geçen ay sonu toplamı. Eksi çıkarsa 0 yapılır."),
          ]) + parca("kaynak/veri.py", "genelkurmay_rusya", [
              ("eski = tablo", "İlk aylarda araçlar iki ayrı alanda tutuluyordu, toplanıp tek kaleme çevrilir."),
              ("akis = aylik_akis", "Günlük toplamlar aylık kayba çevrilir."),
              ("duzeltme = pd.DataFrame", "Genelkurmay'ın kendi düzeltme kayıtları ilgili aydan düşülür."),
          ])), defter="01_veri_kesfi.ipynb")))

    # 3 Özellikler
    t1 = ozellik_tablosu(panel, 1)
    ornek = t1[(t1["seri"] == "gs:RU:tank") & (t1["ay"] == "2026-09")].iloc[0]
    import numpy as np
    def okunur(c):
        v = ornek[c]
        if c.startswith(("kayip", "ort", "karsi", "rus_")):
            return tr(float(np.expm1(v)), 0) + " adet"
        if c in ("degisim_1", "degisim_3", "sapma_6"):
            return ("+" if v >= 0 else "") + yuzde(float(np.expm1(v)), 0)
        if c == "oynaklik_6":
            return tr(v, 2)
        return str(int(v))
    satirlar = "".join(f"<tr><td><code>{c}</code></td><td>{e(a)}</td><td class='sag'>{okunur(c)}</td></tr>" for c, a in OZELLIKLER.items())
    out.append(bolum(3, "s3", "Özellikler", "Her seri-ay için 19 girdi hazırlanıyor; model 'son 3 ayın ortalamasına göre ne kadar değişecek?' sorusunu öğreniyor.",
        f'<div class="iki"><div class="kart"><h4>Örnek satır: Rusya tank, Eylül 2026</h4><div class="tablo-kap uzun"><table><thead><tr><th>Girdi</th><th>Anlamı</th><th>Değer</th></tr></thead><tbody>{satirlar}</tbody></table></div></div>'
        f'<div><div class="kart"><h4>Hedef</h4><p class="formul">hedef = log(1 + h ay sonraki kayıp) − log(1 + son 3 ay ortalaması)</p>'
        f'<p>Bu satırda son 3 ay ortalaması <b>{tr(float(ornek["taban"]), 0)}</b> tank. 1 ay sonra gerçekte <b>{tr(float(ornek["gercek"]), 0)}</b> oldu, '
        f'yani hedef = <b>{tr(float(ornek["hedef"]), 3)}</b>.</p><p class="dipnot">Oran öğrenildiği için personel (ayda ~30 bin) ile uçak (ayda ~5) aynı modelde öğrenilebiliyor.</p></div>'
        + maddeler("Girdiler yalnızca o aya kadarki veriden hesaplanır: gelecek bilgisi sızmaz.",
                   "Sayısal girdiler log ölçeğinde: büyük sıçramalar modeli bozmasın diye.",
                   "Karşı taraf ve Rusya'nın personel/topçu/İHA kaybı, diğer serilere ipucu olarak verilir.")
        + "</div></div>"
        + dugmeler("ozellik", kod=("Özellik tablosu", parca("kaynak/ozellikler.py", "seri_ozellikleri", [
              ("log = np.log1p(deger)", "Kayıplar log ölçeğine çevrilir: log(1 + x)."),
              ("kayip_{k}", "Bu ay ve 1-5 ay önceki değerler."),
              ("for n in (3, 6, 12)", "Son 3, 6 ve 12 ayın ortalamaları."),
              ('o["oynaklik_6"]', "Son 6 aydaki inip çıkma (standart sapma)."),
              ('o["degisim_1"]', "Değişim: son ay ile önceki ay arasındaki fark."),
              ('o["taban"]', "Taban: son 3 ayın ortalaması. Hedef buna göre ölçülür."),
          ]) + parca("kaynak/ozellikler.py", "egitim_satirlari", [
              ("hedef_ay", "T anında yalnızca hedefi T'de veya önce bilinen satırlarla eğitilir: test ayları sızmaz."),
          ])), defter="02_ozellikler.ipynb")))

    # 4 Dürüst ölçüm
    zaman = ('<svg viewBox="0 0 900 150" class="svg"><rect x="20" y="40" width="470" height="44" rx="10" fill="#0071e3" opacity=".18"/>'
             '<text x="255" y="68" text-anchor="middle" class="g-et">Eğitim (her tahmin anında o güne kadarki tüm aylar)</text>'
             '<rect x="490" y="40" width="200" height="44" rx="10" fill="#34c759" opacity=".3"/><text x="590" y="60" text-anchor="middle" class="g-et">Ayar seçimi</text>'
             '<text x="590" y="76" text-anchor="middle" class="g-not">2024-05 → 2025-10</text>'
             '<rect x="690" y="40" width="190" height="44" rx="10" fill="#ff7a00" opacity=".3"/><text x="785" y="60" text-anchor="middle" class="g-et">Test</text>'
             '<text x="785" y="76" text-anchor="middle" class="g-not">2025-10 → 2026-10</text>'
             '<text x="20" y="110" class="g-not">2022-03</text><text x="880" y="110" text-anchor="end" class="g-not">2026-10</text>'
             '<text x="450" y="135" text-anchor="middle" class="g-not">Her tahmin anında model yeniden eğitilir; 1, 2, 3, 4 ve 5 ay sonrası tahmin edilir.</text></svg>')
    out.append(bolum(4, "s4", "Dürüst ölçüm", "Test ayları hiçbir aşamada öğrenmeye ya da ayar seçimine karışmadı.",
        f'<div class="kart">{zaman}</div>'
        + maddeler("Test: son 12 ayın her biri bir tahmin anı; model o ana kadarki veriyle eğitilir, 1-5 ay sonrasını tahmin eder (23 seri x 50 tahmin = 1.150 nokta).",
                   "Ana ölçü <b>dolar hatası</b>: tahmin edilen kayıpların dolar değeri, gerçekleşenden yüzde kaç sapmış? Bütçe dolarla hesaplandığı için bu ölçüyü seçtik.",
                   "İkinci ölçü <b>seri hatası</b>: her serinin kendi yüzde hatası (seriler arası medyan). Küçük kalemlerdeki başarıyı da gösterir.",
                   "Nihai model kuralı baştan belli: makine öğrenmesi modelleri içinde doğrulama hatası en düşük olan. ETS yalnızca istatistik kıyas çizgisidir.")
        + dugmeler("olcum", kod=("Geriye dönük test ve hata ölçüsü", parca("kaynak/degerlendirme.py", "geriye_donuk", [
              ("for T in donem", "Her tahmin anı T için..."),
              ("uygun = ", "...en az 24 aylık geçmişi olan seriler tahmin edilir."),
              ('if model == "ets"', "ETS her seriyi kendi geçmişiyle ayrı ayrı tahmin eder."),
              ("egitim, hedef = ", "ML modelleri: yalnızca T'ye kadar bilinen satırlarla eğitilir."),
              ("tah = geri_cevir", "Log oran tahmini adet tahminine çevrilir."),
          ]) + parca("kaynak/degerlendirme.py", "dolar_hatasi", [
              ("f = s[\"kalem\"].map(fiyatlar())", "Her kalemin birim fiyatı (milyon $)."),
              ("hata=(s[\"tahmin\"]", "Hata = |tahmin - gerçek| x fiyat; toplam = gerçek x fiyat."),
              ('g["oran"]', "Her tahmin anı ve ufuk için oran; sonra ortalaması alınır."),
          ])), defter="05_karsilastirma.ipynb")))

    # 5 Modeller
    out.append(bolum(5, "s5", "Modeller", "'Geçen ay ne olduysa bu ay da o olur' (Naive) kıyası çıkarıldı; yerine üç makine öğrenmesi modeli kondu.",
        '<div class="izgara4">'
        + kart("ETS", "<p>Klasik istatistik. Geçmişin ağırlıklı ortalamasıyla <b>seviye</b> ve <b>eğilim</b> bulur, ileri taşır. Her seriyi tek başına, sadece kendi geçmişiyle tahmin eder.</p><span class='rozet gri'>kıyas çizgisi</span>")
        + kart("Ridge regresyon", "<p>Doğrusal makine öğrenmesi. Her girdiye bir katsayı öğrenir; aşırı büyük katsayılara ceza verir (alpha). En basit ML modeli.</p><span class='rozet'>ML</span>")
        + kart("Random Forest", "<p>Yüzlerce karar ağacı, verinin farklı parçalarıyla <b>bağımsız</b> kurulur; tahmin, ağaçların ortalaması.</p><span class='rozet'>ML</span>")
        + kart("LightGBM", "<p>Karar ağaçları <b>art arda</b> kurulur; her yeni ağaç öncekilerin kalan hatasını düzeltir (gradyan artırma).</p><span class='rozet'>ML</span>")
        + '</div>' + maddeler("Üç ML modeli aynı 19 girdi ve aynı hedefle, aynı eğitim satırlarında eğitilir.",
                               "Hepsi tek bir dosyada, aynı arayüzle: kaynak/modeller.py.")
        + dugmeler("modeller", kod=("Modeller ve ızgaralar", parca("kaynak/modeller.py", "IZGARALAR", [
              ('"ets"', "ETS: sönümlü trend açık/kapalı, log ölçeği açık/kapalı (4 ayar)."),
              ('"ridge"', "Ridge: ceza katsayısı alpha (4 ayar)."),
              ('"rf"', "Random Forest: ağaç derinliği, yaprakta en az örnek, girdi oranı (12 ayar)."),
              ('"lgbm"', "LightGBM: ağaç sayısı, öğrenme hızı, yaprak sayısı, yaprakta en az örnek (36 ayar)."),
          ]) + parca("kaynak/modeller.py", "ml_modeli", [
              ('if ad == "ridge"', "Ridge: sayılar ölçeklenir, kalem kodu 0/1 sütunlarına açılır."),
              ('if ad == "rf"', "Random Forest: 300 ağaç, eksik değerler medyanla doldurulur."),
              ('if ad == "lgbm"', "LightGBM: medyan hedefi (L1), her ağaç verinin ve girdilerin %80'ini görür."),
          ]) + parca("kaynak/modeller.py", "ets_tahmin", [
              ("ExponentialSmoothing", "Toplamsal trendli üstel düzleştirme; katsayılar otomatik bulunur."),
              ("yedek if", "Uyum bozulursa son 3 ayın ortalaması kullanılır."),
          ])), defter="03_modeller.ipynb")))

    # 6 Hiperparametre
    lg = pd.read_csv(S / "ayar" / "lgbm.csv")
    sat = [(f"{i + 1}.", r["dogrulama_hatasi"], "") for i, r in lg.head(12).iterrows()]
    ayar_tab = pd.DataFrame([{"Model": TUM_AD[m], "Denenen": int(k.loc[m, "denenen_ayar"]),
                              "Seçilen ayar": k.loc[m, "secilen_ayar"].strip("{}").replace("'", ""),
                              "Doğrulama hatası": yuzde(k.loc[m, "dogrulama_hatasi"])} for m in k.index])
    ayar_tab = pd.concat([ayar_tab, pd.DataFrame([{"Model": TUM_AD[m], "Denenen": 3,
                          "Seçilen ayar": d.loc[m, "secilen_ayar"].strip("{}").replace("'", ""), "Doğrulama hatası": "-"} for m in d.index])])
    lg_en, lg_kotu = lg["dogrulama_hatasi"].min(), lg["dogrulama_hatasi"].max()
    out.append(bolum(6, "s6", "Hiperparametre", f"{int(k['denenen_ayar'].sum()) + 6} ayar denendi; her model için en iyisi test aylarını görmeden seçildi.",
        '<div class="iki"><div class="kart"><h4>Seçilen ayarlar</h4>' + tablo_html(ayar_tab, ("Denenen", "Doğrulama hatası")) + '</div>'
        + f'<div class="kart"><h4>LightGBM: en iyi 12 ayar (doğrulama dolar hatası)</h4>' + cubuk(sat, vurgu="1.", en=520)
        + f'<p class="dipnot">36 ayar arasında en iyi {yuzde(lg_en)}, en kötü {yuzde(lg_kotu)}. Ayar seçimi fark yaratıyor ama modeli tek başına kurtarmıyor.</p></div></div>'
        + maddeler("Izgara araması: her ayar kombinasyonu doğrulama döneminde (2024-05 → 2025-10) geriye dönük test edilir.",
                   "Seçim ölçüsü test ölçüsüyle aynı: dolar hatası. En düşük olan ayar seçilir, test o ayarla bir kez yapılır.",
                   "Derin ağlar için 3'er mimari denendi (katman ve nöron sayısı, dropout).")
        + dugmeler("ayar", kod=("Hiperparametre seçimi", parca("kaynak/degerlendirme.py", "ayar_sec", [
              ("adaylar = ", "Izgaradaki tüm kombinasyonlar (itertools.product)."),
              ("hatalar = ", "Her ayar doğrulama döneminde geriye dönük test edilir."),
              ("en_iyi = ", "Dolar hatası en düşük ayar seçilir."),
          ])), defter="04_hiperparametre.ipynb")))

    # 7 Kıyas
    hepsi = {**{m: k.loc[m, "test_dolar_hatasi"] for m in k.index}, **{m: d.loc[m, "test_dolar_hatasi"] for m in d.index}}
    sira = sorted(hepsi, key=hepsi.get)
    en_iyi = sira[0]
    sat = [(TUM_AD[m], hepsi[m], "doğrulamayla seçilen nihai model" if m == secilen else "") for m in sira]
    ufuklar = {TUM_AD[m]: [k.loc[m, f"ufuk_{h}"] for h in range(1, 6)] for m in k.index}
    ufuklar.update({TUM_AD[m]: [d.loc[m, f"ufuk_{h}"] for h in range(1, 6)] for m in d.index})
    out.append(bolum(7, "s7", "Kıyas", f"Testte en az hatayı {TUM_AD[en_iyi]} yaptı ({yuzde(hepsi[en_iyi])}); "
                     f"doğrulamaya göre seçilen {TUM_AD[secilen]} {yuzde(hepsi[secilen])} ile yakın.",
        '<div class="kart"><div class="seg" data-hedef="kiyas"><button aria-selected="true" data-s="0">Genel</button><button aria-selected="false" data-s="1">Ufuklara göre</button></div>'
        f'<div class="seg-ic" data-grup="kiyas" data-s="0"><h4>Test dolar hatası (düşük = iyi)</h4>{cubuk(sat, vurgu=TUM_AD[secilen])}</div>'
        f'<div class="seg-ic" data-grup="kiyas" data-s="1" hidden><h4>Kaç ay sonrası tahmin ediliyor?</h4>{cizgi(ufuklar, ["1 ay", "2 ay", "3 ay", "4 ay", "5 ay"])}</div></div>'
        + maddeler(f"Doğrulama döneminde en iyi ETS'ydi ({yuzde(k.loc['ets', 'dogrulama_hatasi'])}); testte ağaç modelleri öne geçti. Kazanan döneme göre değişiyor.",
                   f"Nihai modeli test sonucuna bakarak değil, ML modelleri içinde doğrulama hatasına göre seçtik: {TUM_AD[secilen]}.",
                   f"Uzak ufukta hata büyüyor: 1 ay sonrası için LightGBM {yuzde(k.loc['lgbm', 'ufuk_1'])}, 5 ay sonrası {yuzde(k.loc['lgbm', 'ufuk_5'])}.")
        + dugmeler("kiyas", ayrinti=("Tüm sonuçlar", tablo_html(pd.DataFrame([{
              "Model": TUM_AD[m], "Test dolar hatası": yuzde(hepsi[m]),
              "Seri hatası (medyan)": yuzde(k.loc[m, "test_seri_hatasi_medyan"]) if m in k.index else "-",
              **{f"{h} ay": yuzde(ufuklar[TUM_AD[m]][h - 1]) for h in range(1, 6)}} for m in sira]))), defter="05_karsilastirma.ipynb")))

    # 8 Derin öğrenme
    from kaynak.ozellikler import egitim_satirlari
    satir_sayisi = len(egitim_satirlari(t1, "2025-10"))
    tohum_ozet = tohum.groupby("model")["test_dolar_hatasi"].agg(["min", "max"])
    eg = egri.copy()
    eg["gecmis_ay"] = eg["gecmis_ay"].astype(str)
    sira_eg = ["12", "24", "36", "tümü"]
    egri_ser = {TUM_AD[m]: [float(eg[(eg.model == m) & (eg.gecmis_ay == g)]["test_dolar_hatasi"].iloc[0]) for g in sira_eg]
                for m in ("lgbm", "rf", "mlp", "lstm")}
    en_agac = min(("lgbm", "rf"), key=lambda m: k.loc[m, "test_dolar_hatasi"])
    en_ag = min(("mlp", "lstm"), key=lambda m: d.loc[m, "test_dolar_hatasi"])
    bozulma = {m: v[0] - v[-1] for m, v in zip(("lgbm", "rf", "mlp", "lstm"), egri_ser.values())}
    daha_cok = min(bozulma["mlp"], bozulma["lstm"]) > max(bozulma["lgbm"], bozulma["rf"])
    iddia8 = (f"Sinir ağları en iyi ağaç modelini ({TUM_AD[en_agac]} {yuzde(k.loc[en_agac, 'test_dolar_hatasi'])}) geçemedi"
              if d.loc[en_ag, "test_dolar_hatasi"] > k.loc[en_agac, "test_dolar_hatasi"] else "Sinir ağları ağaç modelleriyle başa baş")
    iddia8 += "; veri azaldıkça ağaç modellerinden daha fazla bozuldular." if daha_cok else "."
    out.append(bolum(8, "s8", "Derin öğrenme", iddia8,
        '<div class="iki"><div class="kart"><div class="seg" data-hedef="derin"><button aria-selected="true" data-s="0">Öğrenme eğrisi</button><button aria-selected="false" data-s="1">Tohum</button></div>'
        f'<div class="seg-ic" data-grup="derin" data-s="0"><h4>Eğitime verilen geçmiş (ay) arttıkça test hatası</h4>{cizgi(egri_ser, ["12 ay", "24 ay", "36 ay", "tümü"])}</div>'
        f'<div class="seg-ic" data-grup="derin" data-s="1" hidden><h4>Aynı ayar, 3 farklı başlangıç tohumu</h4>'
        + cubuk([(f"{TUM_AD[r.model]} / {r.tohum}", r.test_dolar_hatasi, "") for r in tohum.itertuples()], en=560)
        + f'<p class="dipnot">Yalnızca başlangıç tohumu değişince MLP %{tr(tohum_ozet.loc["mlp", "min"] * 100)} ile %{tr(tohum_ozet.loc["mlp", "max"] * 100)} arasında oynadı.</p></div></div><div class="sayilar">'
        + sayi(tr(d.loc["mlp", "parametre"], 0), "MLP'deki öğrenilen sayı (parametre)")
        + sayi(tr(d.loc["lstm", "parametre"], 0), "LSTM'deki parametre")
        + sayi(tr(satir_sayisi, 0), "eğitim satırı (ilk test anında)")
        + sayi(yuzde(d.loc[en_ag, "test_dolar_hatasi"]), f"en iyi sinir ağı ({TUM_AD[en_ag]}) test hatası")
        + "</div></div>"
        + maddeler(f"Seçilen MLP {tr(d.loc['mlp', 'parametre'], 0)} sayı öğreniyor; ilk test anında {tr(satir_sayisi, 0)} eğitim satırı var (ağ bunun son 6 ayını erken durdurmaya ayırıyor). Öğrenilecek sayı, örnek sayısının ~{tr(d.loc['mlp', 'parametre'] / satir_sayisi, 0)} katı.",
                   f"Öğrenme eğrisi (12 ay → tüm geçmiş): MLP {yuzde(egri_ser[TUM_AD['mlp']][0])} → {yuzde(egri_ser[TUM_AD['mlp']][-1])}, LSTM {yuzde(egri_ser[TUM_AD['lstm']][0])} → {yuzde(egri_ser[TUM_AD['lstm']][-1])}; "
                   f"LightGBM {yuzde(egri_ser[TUM_AD['lgbm']][0])} → {yuzde(egri_ser[TUM_AD['lgbm']][-1])}, Random Forest {yuzde(egri_ser[TUM_AD['rf']][0])} → {yuzde(egri_ser[TUM_AD['rf']][-1])}.",
                   "LSTM her serinin son 12 ayını dizi olarak okur; MLP ağaç modelleriyle aynı girdileri kullanır. İkisi de erken durdurma ile eğitildi.")
        + dugmeler("derin", kod=("Derin öğrenme modelleri (Keras)", parca("kaynak/derin.py", "model_kur", [
              ('if tur == "mlp"', "MLP: tam bağlı katmanlar (ReLU) ve dropout."),
              ("keras.layers.LSTM", "LSTM: son 12 ayı sırayla okuyan tekrarlayan katman."),
              ("Concatenate", "LSTM çıktısı, kalem ve taraf bilgisiyle birleştirilir."),
              ("keras.layers.Dense(len(UFUKLAR))", "Tek seferde 5 çıkış: 1-5 ay sonrası."),
          ]) + parca("kaynak/derin.py", "egit_tahmin", [
              ("bilinen = ", "Her satırın her ufku için: hedef ayı T'de veya önce mi? Değilse hedef NaN yapılır."),
              ("sinir = ", "Erken durdurma için en son 6 ayın satırları (tüm serilerden) ayrılır."),
              ("keras.utils.set_random_seed", "Sabit başlangıç tohumu: aynı ayarla aynı sonuç."),
              ("model.fit(", "En fazla 200 tur; ayrılan 6 ayda hata 15 tur düşmezse durur."),
          ]) + parca("kaynak/derin.py", "maskeli_mae", [
              ("tf.math.is_nan", "Henüz bilinmeyen ufuklar kayba katılmaz (gelecek bilgisi sızmasın)."),
          ])), defter="06_derin_ogrenme.ipynb")))

    # 9 Bütçe
    toplam = butce.groupby("pencere")["ihtiyac"].sum()
    b1 = butce[butce["pencere"] == 1].sort_values("ihtiyac", ascending=False)
    b1 = b1[b1["ihtiyac"] > 0.5]
    tehdit_pay = b1["tehdit"].sum() / b1["ihtiyac"].sum()
    out.append(bolum(9, "s9", "Bütçe", f"{TUM_AD[secilen]} tahminiyle gelecek ay için ~{tr(toplam[1] / 1000, 1)} milyar $ çıkıyor; "
                     f"bunun içinde varsayıma dayalı tehdit payı {yuzde(tehdit_pay, 0)}.",
        '<div class="iki"><div class="kart"><h4>Gelecek 1 ay, kalem kalem (milyon $)</h4>'
        + cubuk([(r.ad, r.ihtiyac, f"yerine koyma {tr(r.yerine_koyma, 0)} + tehdit {tr(r.tehdit, 0)}") for r in b1.itertuples()],
                bicim=lambda v: tr(v, 0), renk="#34c759", en=560)
        + '</div><div class="sayilar">' + "".join(sayi(f"{tr(toplam[p] / 1000, 1)} mr $", f"gelecek {p} ay") for p in (1, 3, 5))
        + sayi(tr(kappa(), 3), "κ = Ukrayna / Rusya askerî harcaması (SIPRI 2025)") + "</div></div>"
        + maddeler("İhtiyaç = <b>yerine koyma</b> (Ukrayna'nın tahmini kayıp değeri) + <b>tehdit karşılığı</b> (Rusya'nın tahmini kayıp değeri x eşleştirme payı x κ).",
                   f"Yapay zekâ kayıp tahmininde kullanılıyor. Tutarda tehdit payı {yuzde(tehdit_pay, 0)}: eşleştirme tablosu ve κ bizim varsayımımız, değiştirilebilir. En büyük kalem Rus İHA kayıpları, onların birim fiyatı da en belirsiz olanı.",
                   "Birim fiyatlar index.minfin.com.ua'daki Forbes Ukraine maliyetlerinden, personel için Re:Russia'dan. Ukrayna'nın kayıplarına da Rus ortalama fiyatları uygulanır (Batı sistemleri daha pahalı, yani alt sınır).")
        + dugmeler("butce", kod=("Bütçe hesabı", parca("kaynak/butce.py", "butce_ihtiyaci", [
              ('t["deger"] = ', "Tahmini adet x birim fiyat = dolar değeri."),
              ('if r["taraf"] == "UA"', "Ukrayna'nın kaybı: ilgili bütçe kalemine yerine koyma maliyeti olarak eklenir."),
              ('if r["taraf"] == "RU"', "Rusya'nın kaybı: eşleştirme payı ve κ ile tehdit karşılığına eklenir."),
          ])), defter="07_butce.ipynb")))

    # 10 Sonuç
    out.append(bolum(10, "s10", "Sonuç", "Ağaç modelleri en iyi sonucu verdi; derin öğrenme için veri yetersiz.",
        '<div class="izgara3">'
        + kart("Hangi model?", f"<p>Testte {TUM_AD[en_iyi]} önde ({yuzde(hepsi[en_iyi])}). Doğrulamaya göre seçilen {TUM_AD[secilen]} {yuzde(hepsi[secilen])}. ETS {yuzde(hepsi['ets'])}, Ridge {yuzde(hepsi['ridge'])}.</p>")
        + kart("Ayar seçimi", "<p>Her model için ızgara araması, test aylarını görmeden. Seçilen ayarlar sabitlendi.</p>")
        + kart("Derin öğrenme", f"<p>MLP {yuzde(hepsi['mlp'])}, LSTM {yuzde(hepsi['lstm'])}. En iyi ağaç modelinin gerisinde kaldılar; veri azaldıkça da daha fazla bozuldular.</p>")
        + '</div>' + maddeler("Sınırlar: Genelkurmay rakamları iddiadır; Oryx alt sınırdır; savaşın gidişatı değiştikçe geçmiş kalıplar bozulabilir.",
                              "Uzak ufuk (4-5 ay) tahminleri belirgin şekilde daha belirsiz.",
                              "Bütçe sonucu varsayımlara (κ, eşleştirme, birim fiyat) duyarlıdır."), "orta"))
    return out


def kod_bolumu():
    dosyalar = sorted(p for p in (KOK / "kaynak").glob("*.py") if p.name != "__init__.py")
    parcalar = []
    for p in dosyalar:
        rel = p.relative_to(KOK).as_posix()
        renkli = renklendir(p.read_text(encoding="utf-8"))
        kod = "".join(f'<div class="sat"><span class="no">{i}</span><code>{s or " "}</code></div>' for i, s in enumerate(renkli, 1))
        parcalar.append(f'<details class="kart dosya"><summary><code>{rel}</code><span>{len(p.read_text(encoding="utf-8").splitlines())} satır</span>'
                        f'<a href="{GITHUB}{rel}" target="_blank" rel="noopener">GitHub</a></summary><div class="kod tam">{kod}</div></details>')
    defterler = sorted((KOK / "defterler").glob("*.ipynb"))
    dl = "".join(f'<li><a href="{GITHUB}defterler/{p.name}" target="_blank" rel="noopener">{p.name}</a></li>' for p in defterler)
    toplam = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in dosyalar)
    return (f'<section class="bolum" id="kod" data-ad="Kaynak"><div class="kapsayici"><div class="etiket"><i>K</i>Kaynak kod</div>'
            f'<h2 class="iddia">Tüm proje {len(dosyalar)} dosya, {tr(toplam, 0)} satır Türkçe Python.</h2>{"".join(parcalar)}'
            f'<div class="kart"><h4>Jupyter defterleri (adım adım değer analizi)</h4><ul class="maddeler">{dl}</ul></div></div></section>')


CSS = """
:root{--bg:#f5f5f7;--yuzey:#fff;--yazi:#1d1d1f;--soluk:#6e6e73;--cizgi:rgba(0,0,0,.09);--iz:rgba(0,0,0,.06);--vurgu:#0071e3;
--golge:0 1px 2px rgba(0,0,0,.04),0 8px 24px rgba(0,0,0,.05);--kod-zemin:#fbfbfd;--kk:#ad3da4;--ks:#c4361f;--kn:#1c4fd6;--kc:#6e7781;--kf:#1b7f8c}
html[data-tema=koyu]{--bg:#000;--yuzey:#1c1c1e;--yazi:#f5f5f7;--soluk:#a1a1a6;--cizgi:rgba(255,255,255,.12);--iz:rgba(255,255,255,.09);--vurgu:#2997ff;
--golge:0 1px 2px rgba(0,0,0,.4),0 8px 24px rgba(0,0,0,.35);--kod-zemin:#0f0f11;--kk:#ff7ab2;--ks:#ff8170;--kn:#d9c97c;--kc:#8a96a3;--kf:#67d4c0}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--yazi);font:17px/1.5 -apple-system,BlinkMacSystemFont,"SF Pro Display","Inter","Segoe UI",sans-serif;padding-bottom:40px}
a{color:var(--vurgu)}code{font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-size:.9em}
.nav{position:fixed;top:0;left:0;right:0;height:52px;z-index:60;background:color-mix(in srgb,var(--bg) 80%,transparent);backdrop-filter:blur(20px);border-bottom:1px solid var(--cizgi)}
.nav .ic{max-width:1240px;height:100%;margin:0 auto;padding:0 20px;display:flex;align-items:center;gap:4px;overflow-x:auto}
.nav a{font-size:14px;color:var(--soluk);text-decoration:none;padding:6px 10px;border-radius:999px;white-space:nowrap}
.nav a b{color:var(--vurgu);margin-right:4px}.nav a.secili,.nav a:hover{color:var(--yazi);background:var(--iz)}
.tema{margin-left:auto;border:1px solid var(--cizgi);background:var(--yuzey);border-radius:999px;padding:5px 12px;cursor:pointer;color:var(--yazi);font-size:13px}
.ilerleme{position:absolute;left:0;bottom:-1px;height:2px;width:0;background:var(--vurgu)}
.kapsayici{max-width:1160px;margin:0 auto;padding:0 32px}
section.bolum{min-height:100vh;padding:88px 0 56px;border-bottom:1px solid var(--cizgi);display:flex;align-items:center}
section.bolum>.kapsayici{width:100%}
.etiket{display:inline-flex;align-items:center;gap:8px;font-size:14px;font-weight:600;color:var(--vurgu);margin-bottom:14px}
.etiket i{font-style:normal;display:inline-flex;align-items:center;justify-content:center;min-width:28px;height:28px;border-radius:999px;background:var(--iz)}
h2.iddia{font-size:36px;font-weight:600;letter-spacing:-.02em;line-height:1.15;margin:0 0 32px;max-width:960px}
.kart{background:var(--yuzey);border-radius:18px;box-shadow:var(--golge);padding:24px;margin-bottom:20px}
.kart h4{margin:0 0 10px;font-size:17px}.kart p{margin:6px 0;color:var(--yazi)}
.iki{display:grid;grid-template-columns:1.5fr 1fr;gap:20px}.izgara3{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}
.izgara4{display:grid;grid-template-columns:repeat(4,1fr);gap:20px}
.iki>*,.izgara3>*,.izgara4>*,.sayilar>*{min-width:0}
.sayilar{display:grid;grid-template-columns:1fr 1fr;gap:16px;align-content:start}
.sayi b{display:block;font-size:34px;font-weight:600;color:var(--vurgu);letter-spacing:-.02em}.sayi span{color:var(--soluk);font-size:14px}
.maddeler{margin:8px 0 18px;padding-left:22px}.maddeler li{margin:6px 0}.maddeler li::marker{color:var(--vurgu)}
.dipnot{color:var(--soluk);font-size:14px}.formul{font-family:ui-monospace,Menlo,Consolas,monospace;background:var(--iz);padding:10px 12px;border-radius:10px;font-size:14px}
.rozet{display:inline-block;margin-top:8px;font-size:12px;font-weight:600;padding:3px 10px;border-radius:999px;background:var(--vurgu);color:#fff}.rozet.gri{background:#8e8e93}
.dugmeler{display:flex;gap:10px;flex-wrap:wrap}
.dugme{border:1px solid var(--cizgi);background:var(--yuzey);color:var(--yazi);border-radius:999px;padding:8px 16px;font-size:14px;cursor:pointer;text-decoration:none;display:inline-block}
.dugme:hover{border-color:var(--vurgu);color:var(--vurgu)}
.svg{width:100%;height:auto;display:block}.g-et{font-size:13px;fill:var(--yazi)}.g-deger{font-size:13px;font-weight:600;fill:var(--yazi)}
.g-not{font-size:11px;fill:var(--soluk)}
.lejant{display:flex;flex-wrap:wrap;gap:14px;font-size:13px;color:var(--soluk);margin-top:6px}.lejant i{display:inline-block;width:12px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}.g-izgara{stroke:var(--cizgi)}
.seg{display:inline-flex;background:var(--iz);border-radius:999px;padding:3px;margin-bottom:14px}
.seg button{border:0;background:none;padding:6px 14px;border-radius:999px;cursor:pointer;font-size:14px;color:var(--soluk)}
.seg button[aria-selected=true]{background:var(--yuzey);color:var(--yazi);box-shadow:var(--golge)}
.tablo-kap{overflow-x:auto}.kart .tablo-kap.uzun{max-height:430px;overflow-y:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:7px 10px;border-bottom:1px solid var(--cizgi);text-align:left}
th{color:var(--soluk);font-weight:500}td.sag,th.sag{text-align:right}
.pencere{position:fixed;inset:0;z-index:90;background:rgba(0,0,0,.35);display:none;align-items:flex-start;justify-content:center;padding:60px 20px;overflow:auto}
.pencere.acik{display:flex}.pencere .ic{background:var(--yuzey);border-radius:20px;max-width:1200px;width:100%;padding:24px 28px;box-shadow:var(--golge)}
.pencere .bas{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}.pencere h3{margin:0}
.parca{margin:0 0 22px}.parca figcaption{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px;font-size:14px}
.parca .araclar{margin-left:auto;display:flex;gap:8px}
.parca-govde{display:grid;grid-template-columns:1.6fr 1fr;gap:16px}
.kod{background:var(--kod-zemin);border:1px solid var(--cizgi);border-radius:12px;padding:10px 0;font-size:13px;overflow-x:auto}
.kod.tam{max-height:520px;overflow:auto}
.sat{display:flex;gap:10px;padding:0 12px;white-space:pre;line-height:1.55}
.sat .no{color:var(--soluk);min-width:3ch;text-align:right;user-select:none}.sat .im{min-width:22px}
.sat .im b{display:inline-flex;width:18px;height:18px;border-radius:999px;background:var(--vurgu);color:#fff;font-size:11px;align-items:center;justify-content:center}
.sat.yanik{background:color-mix(in srgb,var(--vurgu) 16%,transparent)}
.adimlar{list-style:none;padding:0;margin:0}.adimlar li{display:flex;gap:10px;padding:8px 10px;border-radius:10px;font-size:14px;cursor:pointer}
.adimlar li b{flex:none;width:22px;height:22px;border-radius:999px;background:var(--iz);display:inline-flex;align-items:center;justify-content:center;font-size:12px}
.adimlar li.yanik{background:color-mix(in srgb,var(--vurgu) 12%,transparent)}.adimlar li.yanik b{background:var(--vurgu);color:#fff}
.k{color:var(--kk)}.s{color:var(--ks)}.n{color:var(--kn)}.c{color:var(--kc);font-style:italic}.f{color:var(--kf);font-weight:600}
details.dosya summary{cursor:pointer;display:flex;gap:14px;align-items:center}details.dosya summary span{color:var(--soluk);font-size:13px}
details.dosya summary a{margin-left:auto;font-size:13px}details.dosya .kod{margin-top:12px}
.alt{position:fixed;left:0;right:0;bottom:0;height:30px;display:flex;align-items:center;justify-content:space-between;padding:0 20px;font-size:12px;color:var(--soluk);background:color-mix(in srgb,var(--bg) 85%,transparent);backdrop-filter:blur(20px);border-top:1px solid var(--cizgi);z-index:50}
section.orta h2.iddia{font-size:44px}
@media(max-width:900px){.kart:has(svg.svg){overflow-x:auto}.kart svg.svg{min-width:560px}.alt span:last-child{display:none}.alt{font-size:11px}.iki,.izgara3,.izgara4,.parca-govde{grid-template-columns:1fr}.kart{padding:16px}.pencere{padding:10px}.pencere .ic{padding:16px}.parca .araclar{margin-left:0}h2.iddia{font-size:28px}section.orta h2.iddia{font-size:32px}.kapsayici{padding:0 18px}section.bolum{min-height:auto}}
"""

JS = """
const B=[...document.querySelectorAll('section.bolum')];
const nav=document.querySelector('.nav .ic');
B.forEach((b,i)=>{const a=document.createElement('a');a.href='#'+b.id;a.innerHTML=(b.id==='kod'?'':'<b>'+(i+1)+'</b>')+b.dataset.ad;nav.insertBefore(a,nav.querySelector('.tema'));});
const L=[...nav.querySelectorAll('a')];
function aktif(){let k=0;B.forEach((b,i)=>{if(b.getBoundingClientRect().top<window.innerHeight*.4)k=i});L.forEach((a,i)=>a.classList.toggle('secili',i===k));
 document.querySelector('.ilerleme').style.width=(100*(k+1)/B.length)+'%';return k}
addEventListener('scroll',aktif,{passive:true});aktif();
addEventListener('keydown',ev=>{if(document.querySelector('.pencere.acik')){if(ev.key==='Escape')kapat();return}
 if(ev.key==='ArrowRight'||ev.key==='ArrowDown'&&ev.ctrlKey){ev.preventDefault();const k=aktif();B[Math.min(k+1,B.length-1)].scrollIntoView()}
 if(ev.key==='ArrowLeft'){ev.preventDefault();const k=aktif();B[Math.max(k-1,0)].scrollIntoView()}
 if(ev.key==='t'||ev.key==='T')tema()});
function tema(){const h=document.documentElement;h.dataset.tema=h.dataset.tema==='koyu'?'acik':'koyu';try{localStorage.setItem('tema',h.dataset.tema)}catch(e){}}
try{const t=localStorage.getItem('tema');if(t)document.documentElement.dataset.tema=t}catch(e){}
document.querySelector('.tema').onclick=tema;
document.querySelectorAll('.seg').forEach(s=>s.querySelectorAll('button').forEach(b=>b.onclick=()=>{
 s.querySelectorAll('button').forEach(x=>x.setAttribute('aria-selected',x===b));
 document.querySelectorAll('.seg-ic[data-grup="'+s.dataset.hedef+'"]').forEach(p=>p.hidden=p.dataset.s!==b.dataset.s)}));
const P=document.querySelector('.pencere'),PI=P.querySelector('.govde');let zaman=null;
function kapat(){P.classList.remove('acik');clearInterval(zaman);PI.innerHTML=''}
P.querySelector('.kapat').onclick=kapat;P.onclick=ev=>{if(ev.target===P)kapat()};
function yak(f,i){f.querySelectorAll('[data-i]').forEach(x=>x.classList.toggle('yanik',+x.dataset.i===i));
 const s=f.querySelector('.sat[data-i="'+i+'"]');if(s)s.scrollIntoView({block:'nearest'})}
document.querySelectorAll('[data-pen]').forEach(b=>b.onclick=()=>{const k=document.getElementById(b.dataset.pen);
 P.querySelector('h3').textContent=k.dataset.baslik;PI.innerHTML=k.innerHTML;P.classList.add('acik');
 PI.querySelectorAll('.parca').forEach(f=>{f.querySelectorAll('.adimlar li').forEach(li=>li.onmouseenter=li.onclick=()=>yak(f,+li.dataset.i));
  f.querySelectorAll('.sat[data-i]').forEach(s=>s.onmouseenter=()=>yak(f,+s.dataset.i));
  const ad=f.querySelector('.adim');if(ad)ad.onclick=()=>{clearInterval(zaman);const n=f.querySelectorAll('.adimlar li').length;let i=0;yak(f,0);
   zaman=setInterval(()=>{i++;if(i>=n){clearInterval(zaman);return}yak(f,i)},1600)}})});
"""


def olustur():
    govde = "".join(bolumler()) + kod_bolumu()
    sayfa = f"""<!DOCTYPE html><html lang="tr" data-tema="acik"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Savaş verisinden bütçe ihtiyacı: yapay zekâ ile kayıp tahmini</title>
<style>{CSS}</style></head><body><nav class="nav"><div class="ic"><button class="tema" title="Tema (T)">Tema</button></div><div class="ilerleme"></div></nav>
{govde}<div class="pencere" role="dialog"><div class="ic"><div class="bas"><h3></h3><button class="dugme kapat">Kapat (Esc)</button></div><div class="govde"></div></div></div>
<div class="alt"><span>Eğitim amaçlıdır. Genelkurmay rakamları resmî iddiadır, Oryx alt sınırdır.</span><span>Sol/sağ ok: bölüm · T: tema</span></div>
<script>{JS}</script></body></html>"""
    (KOK / "sunum" / "index.html").write_text(sayfa, encoding="utf-8")
    print("sunum/index.html yazıldı:", len(sayfa) // 1024, "KB")


if __name__ == "__main__":
    olustur()
