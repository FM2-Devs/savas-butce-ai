"""Sunum sitesini üretir: sunum/index.html (tek dosya, internetsiz açılır).

Çalıştırma (proje kökünden):  python sunum/olustur.py
Sayılar sonuclar/ altındaki CSV dosyalarından, kodlar kaynak/ altından okunur. Elle sayı yazılmaz.
"""
import ast
import html
import io
import keyword
import sys
import tokenize
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from kaynak.butce import kappa_hesapla  # noqa: E402
from kaynak.modeller import MODEL_ADLARI  # noqa: E402
from kaynak.veri import aylik_kayip_tablosunu_oku  # noqa: E402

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


def yorum_satirlari(dosya):
    """Dosyadaki yalnızca yorumdan (#) ya da açıklama metninden (docstring) oluşan satır numaraları."""
    metin = (KOK / dosya).read_text(encoding="utf-8")
    satirlar = metin.split("\n")
    yorumlar = {n for n, s in enumerate(satirlar, 1) if s.strip().startswith("#")}
    for dugum in ast.walk(ast.parse(metin)):
        if isinstance(dugum, (ast.Module, ast.FunctionDef, ast.ClassDef)) and dugum.body:
            ilk = dugum.body[0]
            if isinstance(ilk, ast.Expr) and isinstance(getattr(ilk, "value", None), ast.Constant) and isinstance(ilk.value.value, str):
                yorumlar.update(range(ilk.lineno, ilk.end_lineno + 1))
    return yorumlar


def parca(dosya, ad, adimlar):
    """Bir işlevin kodu + adım adım açıklamalar. adimlar: [(satırda geçen metin, açıklama), ...]
    Yorum satırları işaretlenir; sitede "Yorumları göster" düğmesiyle açılıp kapanır (başta kapalı)."""
    bas, son = islev_araligi(dosya, ad)
    satirlar = (KOK / dosya).read_text(encoding="utf-8").split("\n")
    renkli = renklendir("\n".join(satirlar))
    yorum = yorum_satirlari(dosya)
    isaret = {}
    for i, (metin, _) in enumerate(adimlar):
        bul = [n for n in range(bas, son + 1) if metin in satirlar[n - 1] and n not in yorum]
        if not bul:
            raise KeyError(f"{dosya}:{ad}: '{metin}' bulunamadı")
        isaret.setdefault(bul[0], i)

    def sinif(n):
        return "sat" + (" ac" if n in isaret else "") + (" yorum-sat" if n in yorum else "")
    kod = "".join(
        f'<div class="{sinif(n)}"{f" data-i={isaret[n]}" if n in isaret else ""}>'
        f'<span class="im">{f"<b>{isaret[n] + 1}</b>" if n in isaret else ""}</span><span class="no">{n}</span>'
        f'<code>{renkli[n - 1] or " "}</code></div>' for n in range(bas, son + 1))
    aciklama = "".join(f'<li data-i="{i}"><b>{i + 1}</b><span>{e(a)}</span></li>' for i, (_, a) in enumerate(adimlar))
    return (f'<figure class="parca"><figcaption><a href="{GITHUB}{dosya}#L{bas}-L{son}" target="_blank" rel="noopener">'
            f'{dosya}:{bas}-{son}</a><span class="araclar"><button class="dugme yorum-dugme" aria-pressed="false">Yorumları göster</button>'
            f'<button class="dugme adim">Adım adım çalıştır</button>'
            f'<a class="dugme" href="{GITHUB}{dosya}#L{bas}-L{son}" target="_blank" rel="noopener">GitHub\'da aç</a></span>'
            f'</figcaption><div class="parca-govde"><div class="kod yorumsuz">{kod}</div><ol class="adimlar">{aciklama}</ol></div></figure>')


# ---------------------------------------------------------------- grafikler (SVG)
def cubuk(satirlar, vurgu=None, bicim=yuzde, en=640, renk="#0071e3", ust=None, sol=190):
    """Yatay çubuk grafik. satirlar: [(etiket, değer, alt_not)]"""
    ust = ust or max(v for _, v, _ in satirlar) * 1.12
    h, ara = 26, 12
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


def dugmeler(bolum, kod=None, defter=None, ayrinti=None):
    d = []
    if kod:
        d.append(f'<button class="dugme" data-pen="k-{bolum}">Kodu göster</button>')
    if ayrinti:
        d.append(f'<button class="dugme" data-pen="a-{bolum}">Ayrıntı</button>')
    for df in ([defter] if isinstance(defter, str) else defter or []):
        d.append(f'<button class="dugme" data-defter="defterler/{df[:-6]}.html" data-baslik="Defter: {df}">Defteri aç ({df[:2]})</button>')
    pen = ""
    if kod:
        pen += f'<div class="pen-ic" id="k-{bolum}" data-baslik="{e(kod[0])}" hidden>{kod[1]}</div>'
    if ayrinti:
        pen += f'<div class="pen-ic" id="a-{bolum}" data-baslik="{e(ayrinti[0])}" hidden>{ayrinti[1]}</div>'
    return f'<div class="dugmeler">{"".join(d)}</div>{pen}'


# Ayarların koddaki adı -> sitede görünen Türkçe adı
AYAR_ADLARI = {"sonumlu": "Sönümlü trend", "log_olcek": "Log ölçeği", "alpha": "Ceza katsayısı (alpha)",
               "max_depth": "Ağaç derinliği", "min_samples_leaf": "Yaprakta en az örnek",
               "max_features": "Bölmede bakılan girdi", "n_estimators": "Ağaç sayısı", "learning_rate": "Öğrenme hızı",
               "num_leaves": "Yaprak sayısı", "min_child_samples": "Yaprakta en az örnek",
               "katmanlar": "Katmanlardaki nöron", "dropout": "Dropout", "birim": "LSTM birimi"}


def ayar_kutulari(ayar_metni):
    """Seçilen ayarı ("{'alpha': 1}" gibi metin) her parametre ayrı kutuda olacak şekilde yazar."""
    def deger_yaz(ad, v):
        if isinstance(v, bool):
            return "Açık" if v else "Kapalı"
        if v is None:
            return "Sınırsız"
        if isinstance(v, tuple):
            return " → ".join(map(str, v))
        if ad in ("max_features", "dropout"):
            return yuzde(v, 0)
        return str(v).replace(".", ",")
    return '<div class="ayar-kutulari">' + "".join(
        f'<span class="ayar-kutu"><small>{e(AYAR_ADLARI[ad])}</small><b>{e(deger_yaz(ad, v))}</b></span>'
        for ad, v in ast.literal_eval(ayar_metni).items()) + "</div>"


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
    """Sadeleştirilmiş site: 6 bölüm (Veri seti, Modeller, Hiperparametre, Kıyas, Bütçe, Sonuç)."""
    panel = aylik_kayip_tablosunu_oku()
    k = pd.read_csv(S / "model_karsilastirma.csv").set_index("model")
    d = pd.read_csv(S / "derin" / "ozet.csv").set_index("model")
    butce = pd.read_csv(S / "butce_ihtiyaci.csv")
    secilen = butce["model"].iloc[0]
    hepsi = {**{m: k.loc[m, "test_dolar_hatasi"] for m in k.index}, **{m: d.loc[m, "test_dolar_hatasi"] for m in d.index}}
    sira = sorted(hepsi, key=hepsi.get)
    en_iyi = sira[0]
    out = []

    # 1 Veri seti
    ru, ua = (panel[panel["taraf"] == t]["seri"].nunique() for t in ("RU", "UA"))
    akis = ('<svg viewBox="0 0 900 170" class="svg" role="img">'
            '<rect x="10" y="20" width="230" height="52" rx="12" fill="#0071e3" opacity=".15"/>'
            '<text x="125" y="42" text-anchor="middle" class="g-deger">Genelkurmay</text><text x="125" y="60" text-anchor="middle" class="g-not">Rusya\'nın kayıpları (iddia)</text>'
            '<rect x="10" y="98" width="230" height="52" rx="12" fill="#ff7a00" opacity=".18"/>'
            '<text x="125" y="120" text-anchor="middle" class="g-deger">Oryx</text><text x="125" y="138" text-anchor="middle" class="g-not">Ukrayna\'nın kayıpları (fotoğraflı)</text>'
            '<path d="M244 46 L330 80 M244 124 L330 90" stroke="currentColor" opacity=".35" stroke-width="2" fill="none"/>'
            '<rect x="335" y="56" width="230" height="58" rx="12" fill="#34c759" opacity=".2"/>'
            f'<text x="450" y="80" text-anchor="middle" class="g-deger">Aylık kayıp tablosu</text><text x="450" y="98" text-anchor="middle" class="g-not">{ru + ua} seri x {panel["ay"].nunique()} ay</text>'
            '<path d="M569 85 L650 85" stroke="currentColor" opacity=".35" stroke-width="2"/>'
            '<rect x="655" y="56" width="235" height="58" rx="12" fill="#af52de" opacity=".18"/>'
            '<text x="772" y="80" text-anchor="middle" class="g-deger">19 girdi + hedef</text><text x="772" y="98" text-anchor="middle" class="g-not">modelin öğrendiği tablo</text></svg>')
    out.append(bolum(1, "s1", "Veri seti", "İki kaynaktan aylık kayıp tablosu, ondan da modelin öğrendiği tablo üretildi.",
        f'<div class="kart">{akis}</div><div class="izgara4">'
        + sayi(ru, "Rusya serisi") + sayi(ua, "Ukrayna serisi")
        + sayi(panel["ay"].nunique(), f"ay ({panel['ay'].min()} - {panel['ay'].max()})")
        + sayi(tr(len(panel), 0), "satır (seri x ay)") + "</div>"
        + dugmeler("veri", kod=("Veri setinin oluşturulması", parca("kaynak/veri.py", "toplamdan_aylik_kayba", [
              ("ay_sonu_toplami = ", "Her ayın son günündeki toplam kayıp alınır."),
              ("aylik_kayip = ay_sonu_toplami.diff()", "Aylık kayıp = bu ay sonu toplamı - geçen ay sonu toplamı."),
          ]) + parca("kaynak/ozellikler.py", "tek_serinin_girdileri", [
              ("log_kayip = np.log1p", "Kayıplar log ölçeğine çevrilir: log(1 + x)."),
              ('f"kayip_{kac_ay_once}"', "Bu ay ve 1-5 ay önceki kayıplar."),
              ("for ay_sayisi in (3, 6, 12)", "Son 3, 6 ve 12 ayın ortalamaları."),
              ('girdiler["degisim_1"]', "Değişim: bu ay ile geçen ay arasındaki fark."),
              ('girdiler["son3_ortalama"]', "Son 3 ayın ortalaması: hedef buna göre ölçülür."),
          ])), defter=("01_veri_kesfi.ipynb", "02_ozellikler.ipynb"))))

    # 2 Modeller
    out.append(bolum(2, "s2", "Modeller", "Bir istatistik yöntemi, üç makine öğrenmesi ve iki derin öğrenme modeli aynı koşullarda yarıştı.",
        '<div class="izgara3">'
        + kart("ETS", "<p>Geçmişten seviye ve eğilim bulur, ileri taşır.</p><span class='rozet gri'>istatistik</span>")
        + kart("Ridge regresyon", "<p>Her girdiye bir katsayı öğrenen doğrusal model.</p><span class='rozet'>ML</span>")
        + kart("Random Forest", "<p>Bağımsız karar ağaçlarının ortalaması.</p><span class='rozet'>ML</span>")
        + kart("LightGBM", "<p>Art arda kurulan ağaçlar; her biri öncekinin hatasını düzeltir.</p><span class='rozet'>ML</span>")
        + kart("MLP", "<p>Girdileri art arda nöron katmanlarından geçiren sinir ağı.</p><span class='rozet derin'>derin öğrenme</span>")
        + kart("LSTM", "<p>Son 12 ayı sırayla okuyup aklında tutan sinir ağı.</p><span class='rozet derin'>derin öğrenme</span>")
        + '</div>'
        + dugmeler("modeller", kod=("Modeller ve ızgaralar", parca("kaynak/modeller.py", "HIPERPARAMETRE_IZGARALARI", [
              ('"ets"', "ETS: sönümlü trend açık/kapalı, log ölçeği açık/kapalı (4 ayar)."),
              ('"ridge"', "Ridge: ceza katsayısı alpha (4 ayar)."),
              ('"rf"', "Random Forest: ağaç derinliği, yaprakta en az örnek, girdi oranı (12 ayar)."),
              ('"lgbm"', "LightGBM: ağaç sayısı, öğrenme hızı, yaprak sayısı, yaprakta en az örnek (36 ayar)."),
          ]) + parca("kaynak/modeller.py", "makine_ogrenmesi_modeli_kur", [
              ('if model_adi == "ridge"', "Ridge: sayılar ölçeklenir, kalem kodu 0/1 sütunlarına açılır."),
              ('if model_adi == "rf"', "Random Forest: 300 ağaç, eksik değerler medyanla doldurulur."),
              ('if model_adi == "lgbm"', "LightGBM: medyan hedefi (L1), her ağaç verinin ve girdilerin %80'ini görür."),
          ]) + parca("kaynak/modeller.py", "ets_ile_tahmin_et", [
              ("model = ExponentialSmoothing", "Seviye ve eğilim katsayılarını kendisi bulan üstel düzleştirme."),
              ("sonuc[ufuk] = ", "Uçuk bir sonuç çıkarsa son 3 ayın ortalaması kullanılır."),
          ]) + parca("kaynak/derin.py", "sinir_agi_kur", [
              ('if ag_turu == "mlp"', "MLP: art arda tam bağlı katmanlar."),
              ("dropout_katmani = ", "Dropout: eğitimde nöronların bir kısmı rastgele kapatılır, ezberi azaltır."),
              ("keras.layers.LSTM", "LSTM: son 12 ayı sırayla okur."),
              ("keras.layers.Dense(len(UFUKLAR))", "Çıkışta 5 sayı: 1-5 ay sonrası için birer tahmin."),
          ])), defter=("03_modeller.ipynb", "06_derin_ogrenme.ipynb"))))

    # 3 Hiperparametre
    lg = pd.read_csv(S / "ayar" / "lgbm.csv")
    def ayar_etiketi(r):
        return (f"{int(r.n_estimators)} ağaç · öğrenme hızı {tr(r.learning_rate, 2)} · {int(r.num_leaves)} yaprak · "
                f"yaprakta en az {int(r.min_child_samples)} örnek")
    sat = [(ayar_etiketi(r), r.dogrulama_hatasi, "") for r in lg.head(10).itertuples()]
    ayar_satirlari = [(m, int(k.loc[m, "denenen_ayar"]), k.loc[m, "secilen_ayar"]) for m in k.index]
    ayar_satirlari += [(m, 3, d.loc[m, "secilen_ayar"]) for m in d.index]
    ayar_tablosu = "".join(f'<tr><td><b>{e(TUM_AD[m])}</b></td><td>{sayi_} kombinasyon</td><td>{ayar_kutulari(ayar)}</td></tr>'
                           for m, sayi_, ayar in ayar_satirlari)
    ayar_tablosu = ('<div class="tablo-kap"><table class="ayarlar"><thead><tr><th>Model</th><th>Kaç ayar denendi</th>'
                    f'<th>Seçilen ayar</th></tr></thead><tbody>{ayar_tablosu}</tbody></table></div>')
    out.append(bolum(3, "s3", "Hiperparametre", f"{int(k['denenen_ayar'].sum()) + 6} ayar denendi; en iyisi test aylarını görmeden seçildi.",
        '<div class="kart"><h4>Seçilen ayarlar</h4>' + ayar_tablosu + '</div>'
        + '<div class="kart"><h4>LightGBM: denenen 36 ayarın en iyi 10\'u</h4>' + cubuk(sat, vurgu=sat[0][0], en=1000, sol=480) + '</div>'
        + dugmeler("ayar", kod=("Hiperparametre seçimi", parca("kaynak/degerlendirme.py", "en_iyi_ayari_sec", [
              ("aday_ayarlar = ", "Izgaradaki tüm ayar kombinasyonları."),
              ("hatalar = ", "Her ayar, ayar seçimi döneminde (2024-05 → 2025-10) test edilir."),
              ("en_iyi_ayar = ", "Dolar hatası en düşük ayar seçilir."),
          ])), defter="04_hiperparametre.ipynb")))

    # 4 Kıyas
    sat = [(TUM_AD[m], hepsi[m], "bütçede kullanılan model" if m == secilen else "") for m in sira]
    ufuklar = {TUM_AD[m]: [k.loc[m, f"ufuk_{h}"] for h in range(1, 6)] for m in k.index}
    ufuklar.update({TUM_AD[m]: [d.loc[m, f"ufuk_{h}"] for h in range(1, 6)] for m in d.index})
    out.append(bolum(4, "s4", "Kıyas", f"En az hatayı {TUM_AD[en_iyi]} yaptı: {yuzde(hepsi[en_iyi])}.",
        '<div class="kart"><div class="seg" data-hedef="kiyas"><button aria-selected="true" data-s="0">Genel</button><button aria-selected="false" data-s="1">Ufuklara göre</button></div>'
        f'<div class="seg-ic" data-grup="kiyas" data-s="0">{cubuk(sat, vurgu=TUM_AD[secilen])}</div>'
        f'<div class="seg-ic" data-grup="kiyas" data-s="1" hidden><h4>Kaç ay sonrası tahmin ediliyor?</h4>{cizgi(ufuklar, ["1 ay", "2 ay", "3 ay", "4 ay", "5 ay"])}</div>'
        '<p class="dipnot">Dolar hatası: tahmin edilen kayıpların dolar değeri gerçekleşenden yüzde kaç sapmış. Test: son 12 ay, 1-5 ay sonrası.</p>'
        '</div>'
        + dugmeler("kiyas", kod=("Hata ölçüsü", parca("kaynak/degerlendirme.py", "dolar_hatasi_hesapla", [
              ("birim_fiyat = ", "Her kalemin birim fiyatı (milyon $)."),
              ("hata_dolar=", "Hata = |tahmin - gerçek| x fiyat; toplam = gerçek x fiyat."),
              ('her_tahmin_icin["oran"]', "Her tahmin ayı ve ufuk için oran; sonra ortalaması alınır."),
          ])), ayrinti=("Tüm sonuçlar", tablo_html(pd.DataFrame([{
              "Model": TUM_AD[m], "Test dolar hatası": yuzde(hepsi[m]),
              **{f"{h} ay": yuzde(ufuklar[TUM_AD[m]][h - 1]) for h in range(1, 6)}} for m in sira]))), defter=("05_karsilastirma.ipynb", "06_derin_ogrenme.ipynb"))))

    # 5 Bütçe
    toplam = butce.groupby("pencere")["ihtiyac"].sum()
    b1 = butce[butce["pencere"] == 1].sort_values("ihtiyac", ascending=False)
    b1 = b1[b1["ihtiyac"] > 0.5]
    tehdit_pay = b1["tehdit"].sum() / b1["ihtiyac"].sum()
    out.append(bolum(5, "s5", "Bütçe", f"{TUM_AD[secilen]} tahminiyle gelecek ay için ~{tr(toplam[1] / 1000, 1)} milyar $ gerekiyor.",
        '<div class="iki"><div class="kart"><h4>Gelecek 1 ay, kalem kalem (milyon $)</h4>'
        + cubuk([(r.ad, r.ihtiyac, "") for r in b1.itertuples()], bicim=lambda v: tr(v, 0), renk="#34c759", en=560)
        + '<p class="formul">İhtiyaç = yerine koyma + tehdit × κ</p>'
        + f'<p class="dipnot">Tutarın {yuzde(tehdit_pay, 0)} kadarı tehdit payı; eşleştirme ve κ varsayımdır.</p></div><div class="sayilar">'
        + "".join(sayi(f"{tr(toplam[p] / 1000, 1)} mr $", f"gelecek {p} ay") for p in (1, 3, 5))
        + sayi(tr(kappa_hesapla(), 2), "κ (SIPRI 2025)") + "</div></div>"
        + dugmeler("butce", kod=("Bütçe hesabı", parca("kaynak/butce.py", "butce_ihtiyacini_hesapla", [
              ('tablo["deger"] = ', "Tahmini adet x birim fiyat = dolar değeri."),
              ('if satir["taraf"] == "UA"', "Ukrayna'nın kaybı: yerine koyma maliyeti."),
              ('if satir["taraf"] == "RU"', "Rusya'nın kaybı: eşleştirme payı ve κ ile tehdit karşılığı."),
          ])), defter="07_butce.ipynb")))

    # 6 Sonuç
    out.append(bolum(6, "s6", "Sonuç", "Ağaç modelleri en iyi sonucu verdi; derin öğrenme için veri yetersiz.",
        '<div class="izgara3">'
        + kart("En iyi model", f"<p>{TUM_AD[en_iyi]}: {yuzde(hepsi[en_iyi])}</p>")
        + kart("Ayar seçimi", "<p>Izgara araması, test aylarını görmeden.</p>")
        + kart("Derin öğrenme", f"<p>{TUM_AD[min(('mlp', 'lstm'), key=hepsi.get)]}: {yuzde(min(hepsi['mlp'], hepsi['lstm']))}</p>")
        + '</div>', "orta"))
    return out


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
.rozet{display:inline-block;margin-top:8px;font-size:12px;font-weight:600;padding:3px 10px;border-radius:999px;background:var(--vurgu);color:#fff}.rozet.gri{background:#8e8e93}.rozet.derin{background:#af52de}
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
iframe.defter{width:100%;height:78vh;border:1px solid var(--cizgi);border-radius:12px;background:#fff}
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
.kod.yorumsuz .yorum-sat,.kod.yorumsuz .c{display:none}
.dugme.yorum-dugme[aria-pressed=true]{border-color:var(--vurgu);color:var(--vurgu)}
.ayarlar td{vertical-align:middle;padding:10px}.ayarlar td:nth-child(-n+2){white-space:nowrap}
.ayar-kutulari{display:flex;flex-wrap:wrap;gap:8px}.ayar-kutu{background:var(--iz);border-radius:10px;padding:6px 12px;display:inline-flex;flex-direction:column}
.ayar-kutu small{font-size:12px;color:var(--soluk)}.ayar-kutu b{font-size:16px;color:var(--vurgu)}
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
document.querySelectorAll('[data-defter]').forEach(b=>b.onclick=()=>{P.querySelector('h3').textContent=b.dataset.baslik;
 PI.innerHTML='<p class="dipnot"><a href="'+b.dataset.defter+'" target="_blank" rel="noopener">Yeni sekmede aç</a></p><iframe class="defter" src="'+b.dataset.defter+'"></iframe>';P.classList.add('acik')});
document.querySelectorAll('[data-pen]').forEach(b=>b.onclick=()=>{const k=document.getElementById(b.dataset.pen);
 P.querySelector('h3').textContent=k.dataset.baslik;PI.innerHTML=k.innerHTML;P.classList.add('acik');
 PI.querySelectorAll('.parca').forEach(f=>{f.querySelectorAll('.adimlar li').forEach(li=>li.onmouseenter=li.onclick=()=>yak(f,+li.dataset.i));
  f.querySelectorAll('.sat[data-i]').forEach(s=>s.onmouseenter=()=>yak(f,+s.dataset.i));
  const yd=f.querySelector('.yorum-dugme');if(yd)yd.onclick=()=>{const k=f.querySelector('.kod');const acik=k.classList.toggle('yorumsuz')===false;
   yd.textContent=acik?'Yorumları gizle':'Yorumları göster';yd.setAttribute('aria-pressed',acik)};
  const ad=f.querySelector('.adim');if(ad)ad.onclick=()=>{clearInterval(zaman);const n=f.querySelectorAll('.adimlar li').length;let i=0;yak(f,0);
   zaman=setInterval(()=>{i++;if(i>=n){clearInterval(zaman);return}yak(f,i)},1600)}})});
"""


def defterleri_cevir():
    """Jupyter defterlerini siteye HTML olarak koyar (sunum/defterler/), site içinden açılsın diye."""
    from nbconvert import HTMLExporter
    hedef = KOK / "sunum" / "defterler"
    hedef.mkdir(exist_ok=True)
    cevirici = HTMLExporter(template_name="lab")
    for p in sorted((KOK / "defterler").glob("*.ipynb")):
        govde, _ = cevirici.from_filename(str(p))
        (hedef / f"{p.stem}.html").write_text(govde, encoding="utf-8")
    print("defterler HTML'e çevrildi:", len(list(hedef.glob("*.html"))))


def olustur():
    defterleri_cevir()
    govde = "".join(bolumler())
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
