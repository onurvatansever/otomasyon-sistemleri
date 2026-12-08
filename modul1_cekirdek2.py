"""
MHRS Projesi - Modül 1: Veri Yönetimi ve Sentetik Veri Ekibi
Çekirdek 2: Şikayet metinleri ve geçmiş iptal (no-show) sayılarını üreten veri seti.

KVKK uyumlu: Hiçbir gerçek kişi verisi kullanılmaz. Hastalar yalnızca
anonim kimliklerle (H00001, H00002, ...) temsil edilir.

Üretilen dosyalar:
  sikayetler.csv           -> Hasta şikayet metinleri + doğru poliklinik etiketi + aciliyet
                              (Modül 2 - AI Triyaj için eğitim/test verisi)
  hasta_noshow_gecmisi.csv -> Hasta başına geçmiş randevu, gelmeme (no-show) ve iptal sayıları
                              (Modül 3 - No-Show tahmin modeli için veri)
  SQLite veritabanı        -> (--sqlite ile mhrs_cekirdek2.db veya --db ile mevcut DB'ye ekleme)

Kullanım:
  python modul1_cekirdek2.py --sqlite
  python modul1_cekirdek2.py --hastalar hastalar.csv --randevular randevular.csv --db mhrs_modul1.db

Yalnızca Python standart kütüphanesi kullanılır (ek kurulum gerekmez).
"""

import argparse
import csv
import math
import os
import random
import sqlite3
from collections import Counter
from datetime import date, datetime, timedelta

from modul1_sabitler import POLIKLINIK_LISTESI

BELIRTILER = {
    "Kardiyoloji": [
        ("sık sık göğüs ağrısı çekiyorum", 2),
        ("merdiven çıkarken göğsüm sıkışıyor", 2),
        ("gözlerimde kararma oluyor", 1),
        ("kalbim çok hızlı çarpıyor", 1),
        ("ayak bileklerimde şişlik var", 1),
        ("tansiyonum sürekli yüksek çıkıyor", 1),
        ("yürürken çabuk yoruluyorum ve nefesim daralıyor", 1),
    ],
    "Dahiliye": [
        ("sürekli halsiz ve yorgun hissediyorum", 1),
        ("iştahım kesildi, kilo kaybediyorum", 2),
        ("şekerim yüksek çıktı", 1),
        ("çok su içiyorum ve sık sık susuyorum", 1),
        ("kan değerlerimin kontrol edilmesi gerekiyor", 1),
    ],
    "Gastroenteroloji": [
        ("midem sürekli ekşiyor ve yanıyor", 1),
        ("yemekten sonra karnım şişiyor", 1),
        ("uzun süredir kabızlık çekiyorum", 1),
        ("sık sık ishal oluyorum", 1),
        ("dışkımın rengi koyulaştı", 2),
    ],
    "Göz Hastalıkları": [
        ("gözlerim bulanık görüyor", 1),
        ("gözüm kızarıp sulanıyor", 1),
        ("uzağı net göremiyorum", 1),
        ("gözümde batma hissi var", 1),
        ("görüş alanımda siyah noktalar uçuşuyor", 2),
    ],
    "Kulak Burun Boğaz": [
        ("boğazım ağrıyor, yutkunamıyorum", 1),
        ("kulağımda sürekli çınlama var", 1),
        ("burnum sürekli tıkalı", 1),
        ("sesim kısıldı ve geçmiyor", 1),
        ("kulağımdan akıntı geliyor", 1),
        ("horlamam çok arttı", 1),
    ],
    "Ortopedi": [
        ("dizim ağrıyor, merdiven inemiyorum", 1),
        ("belim tutuldu, eğilemiyorum", 1),
        ("omzumu yukarı kaldıramıyorum", 1),
        ("düştükten sonra bileğim şişti", 2),
        ("boynum ağrıyor ve kollarıma vuruyor", 1),
    ],
    "Nöroloji": [
        ("başım çok sık ağrıyor", 1),
        ("ellerimde karıncalanma ve uyuşma var", 1),
        ("sık sık başım dönüyor", 1),
        ("son zamanlarda unutkanlığım arttı", 1),
        ("ellerimde titreme başladı", 1),
    ],
    "Dermatoloji": [
        ("cildimde kaşıntılı kızarıklıklar çıktı", 1),
        ("sivilcelerim bir türlü geçmiyor", 1),
        ("vücudumdaki bir ben şekil değiştirdi", 2),
        ("saçlarım çok fazla dökülüyor", 1),
        ("tırnaklarımda renk değişikliği var", 1),
    ],
    "Göğüs Hastalıkları": [
        ("haftalardır geçmeyen bir öksürüğüm var", 1),
        ("öksürürken balgam çıkarıyorum", 1),
        ("nefes alırken hırıltı oluyor", 1),
        ("geceleri nefesim daralıyor", 2),
        ("sigarayı bırakmak için destek istiyorum", 1),
    ],
    "Üroloji": [
        ("idrar yaparken yanma oluyor", 1),
        ("çok sık idrara çıkıyorum", 1),
        ("böğrümde şiddetli bir ağrı var", 2),
        ("idrarımda kan gördüm", 2),
        ("idrarımı tam boşaltamıyorum", 1),
    ],
    "Kadın Hastalıkları ve Doğum": [
        ("adet düzensizliğim var", 1),
        ("kasık bölgemde ağrı var", 1),
        ("hamilelik kontrolü yaptırmak istiyorum", 1),
        ("adet dönemlerimde çok şiddetli ağrı çekiyorum", 1),
        ("alt karın bölgemde baskı ve ağrı hissediyorum", 1),
        ("rutin jinekolojik kontrol yaptırmak istiyorum", 1),
    ],
    "Psikiyatri": [
        ("geceleri uyuyamıyorum", 1),
        ("sürekli kaygılı ve gerginim", 1),
        ("hiçbir şeyden zevk alamıyorum", 1),
        ("ani panik atakları yaşıyorum", 1),
    ],
}

assert set(BELIRTILER.keys()) == set(POLIKLINIK_LISTESI), "Poliklinik listesi uyumsuz!"

YAS_SINIRLI_BELIRTILER = {
    "hamilelik kontrolü yaptırmak istiyorum": 48,
    "adet düzensizliğim var": 48,
    "adet dönemlerimde çok şiddetli ağrı çekiyorum": 48,
}

SURESIZ_BELIRTILER = {
    "kan değerlerimin kontrol edilmesi gerekiyor",
    "sigarayı bırakmak için destek istiyorum",
    "hamilelik kontrolü yaptırmak istiyorum",
    "rutin jinekolojik kontrol yaptırmak istiyorum",
}

ACIL_BELIRTILER = [
    "sol kolum uyuştu ve şiddetli göğüs ağrım var",
    "yüzümün bir tarafı kaydı ve konuşmakta zorlanıyorum",
    "nefes alamıyorum, dudaklarım morardı",
    "kusmuğumda kan var",
    "bilincim gidip geliyor",
    "çok yüksek ateşim ve ense sertliğim var",
    "hayatımın en şiddetli baş ağrısını yaşıyorum",
    "kazadan sonra başımı çarptım ve kusuyorum",
]

GENEL_BELIRTILER = [
    "biraz ateşim var",
    "kendimi halsiz hissediyorum",
    "uykusuzluk çekiyorum",
    "son günlerde iştahım azaldı",
]

SURELER = [
    "dünden beri", "2 gündür", "3 gündür", "birkaç gündür", "bir haftadır",
    "iki haftadır", "bir aydır", "yaklaşık 3 aydır", "uzun zamandır", "bu sabahtan beri",
]
ACIL_SURELER = ["az önce", "yarım saattir", "bir saattir", "bu sabahtan beri"]
GIRISLER = ["", "", "", "Merhaba, ", "Merhabalar, ", "İyi günler, ", "Doktor bey/hanım, "]
BAGLACLAR = [" ve ", ", ayrıca ", ", bir de ", ". Bunun yanında "]
KAPANISLAR = [
    "", "", "", " Randevu almak istiyorum.", " Hangi bölüme gitmeliyim?",
    " Ne yapmam gerekiyor?", " Çok rahatsızım.", " Kontrol olmak istiyorum.",
]
KANALLAR = ["Web", "Mobil Uygulama", "Chatbot", "ALO 182 Telefon"]
ACILIYET_ETIKET = {1: "Normal", 2: "Öncelikli", 3: "Acil"}

SIKAYET_ALANLARI = [
    "sikayet_id",
    "hasta_id",
    "tarih_saat",
    "kanal",
    "sikayet_metni",
    "hedef_poliklinik",
    "aciliyet_seviyesi",
    "aciliyet_etiketi",
]

NOSHOW_ALANLARI = [
    "hasta_id",
    "yas",
    "cinsiyet",
    "toplam_randevu_24ay",
    "gelinen_randevu",
    "zamaninda_iptal",
    "no_show_sayisi",
    "son_12_ay_no_show",
    "no_show_orani",
    "son_no_show_tarihi",
    "no_show_risk_sinifi",
]


def tr_ilk_harf_buyuk(metin: str) -> str:
    """Türkçe'ye uygun ilk harf büyütme ('i' -> 'İ', 'ı' -> 'I')."""
    if not metin:
        return metin
    ilk = {"i": "İ", "ı": "I"}.get(metin[0], metin[0].upper())
    return ilk + metin[1:]


def tr_kucuk(metin: str) -> str:
    return metin.replace("I", "ı").replace("İ", "i").lower()


def binom(n: int, p: float, rng: random.Random) -> int:
    return sum(1 for _ in range(n) if rng.random() < p)


def poisson(lam: float, rng: random.Random) -> int:
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def rastgele_tarih(baslangic: date, bitis: date, rng: random.Random) -> date:
    return baslangic + timedelta(days=rng.randint(0, (bitis - baslangic).days))


def hastalari_yukle(yol: str, rng: random.Random):
    hastalar = []
    with open(yol, encoding="utf-8-sig", newline="") as f:
        for satir in csv.DictReader(f):
            s = {k.strip().lower(): (v or "").strip() for k, v in satir.items() if k}
            hid = s.get("hasta_id") or s.get("id")
            if not hid:
                continue
            try:
                yas = int(float(s.get("yas") or s.get("yaş") or ""))
            except ValueError:
                yas = rng.randint(18, 85)
            cins = (s.get("cinsiyet") or "").upper()[:1]
            cins = {"K": "K", "F": "K", "E": "E", "M": "E"}.get(cins, rng.choice("KE"))
            hastalar.append({"hasta_id": hid, "yas": yas, "cinsiyet": cins})
    if not hastalar:
        raise SystemExit(f"'{yol}' içinde 'hasta_id' sütunu bulunamadı.")
    return hastalar


def randevu_ozeti_yukle(yol: str, referans_tarih: date):
    """Çekirdek 1 randevu CSV'sinden hasta bazlı geçmiş gözlemleri çıkarır."""
    ref_iso = referans_tarih.isoformat()
    ozet = {}
    with open(yol, encoding="utf-8-sig", newline="") as f:
        for satir in csv.DictReader(f):
            hid = (satir.get("hasta_id") or "").strip()
            if not hid:
                continue
            durum = (satir.get("durum") or "").strip()
            tarih = (satir.get("randevu_tarihi") or "").strip()
            kayit = ozet.setdefault(
                hid,
                {"tamam": 0, "gelmedi": 0, "iptal": 0, "son_gelmedi_tarihi": ""},
            )
            if durum == "Tamamlandı":
                kayit["tamam"] += 1
            elif durum == "Gelmedi":
                kayit["gelmedi"] += 1
                if tarih > kayit["son_gelmedi_tarihi"]:
                    kayit["son_gelmedi_tarihi"] = tarih
            elif durum == "İptal Edildi" and tarih <= ref_iso:
                kayit["iptal"] += 1
    return ozet


def hastalari_uret(sayi: int, rng: random.Random):
    hastalar = []
    for i in range(1, sayi + 1):
        yas = int(min(90, max(18, round(rng.gauss(47, 17)))))
        hastalar.append({"hasta_id": f"H{i:05d}", "yas": yas, "cinsiyet": rng.choice("KE")})
    return hastalar


def sikayet_uret(hasta, rng: random.Random, acil_orani: float):
    if rng.random() < acil_orani:
        poliklinik = "Acil Servis"
        belirtiler = [(rng.choice(ACIL_BELIRTILER), 3)]
    else:
        uygun = [
            p for p in BELIRTILER
            if not (p == "Kadın Hastalıkları ve Doğum" and hasta["cinsiyet"] == "E")
        ]
        agirlik = []
        for p in uygun:
            w = 1.0
            if hasta["yas"] >= 55 and p in ("Kardiyoloji", "Dahiliye", "Göz Hastalıkları", "Ortopedi"):
                w = 2.0
            if hasta["yas"] < 35 and p in ("Dermatoloji", "Psikiyatri", "Kulak Burun Boğaz"):
                w = 1.8
            agirlik.append(w)
        poliklinik = rng.choices(uygun, weights=agirlik)[0]

        uygun_belirtiler = [
            (metin, seviye)
            for metin, seviye in BELIRTILER[poliklinik]
            if hasta["yas"] <= YAS_SINIRLI_BELIRTILER.get(metin, 999)
        ]
        if not uygun_belirtiler:
            uygun_belirtiler = BELIRTILER[poliklinik]

        adet = rng.choices([1, 2], weights=[0.6, 0.4])[0]
        belirtiler = rng.sample(uygun_belirtiler, k=min(adet, len(uygun_belirtiler)))

    aciliyet = max(s for _, s in belirtiler)
    parcalar = [b for b, _ in belirtiler]

    if poliklinik != "Acil Servis" and rng.random() < 0.20:
        parcalar.append(rng.choice(GENEL_BELIRTILER))

    govde = parcalar[0]
    for p in parcalar[1:]:
        govde += rng.choice(BAGLACLAR) + p

    if parcalar[0] not in SURESIZ_BELIRTILER and rng.random() < 0.6:
        sure = rng.choice(ACIL_SURELER if poliklinik == "Acil Servis" else SURELER)
        cumle = f"{tr_ilk_harf_buyuk(sure)} {govde}."
    else:
        cumle = f"{tr_ilk_harf_buyuk(govde)}."

    giris = rng.choice(GIRISLER)
    if giris:
        cumle = giris + tr_kucuk(cumle[0]) + cumle[1:]
    metin = cumle + rng.choice(KAPANISLAR)

    if rng.random() < 0.15:
        metin = tr_kucuk(metin).replace(".", "").replace(",", "").replace("?", "")

    return metin.strip(), poliklinik, aciliyet


def noshow_gecmisi_uret(hasta, rng: random.Random, referans_tarih: date, gozlenen=None):
    yas = hasta["yas"]
    beklenen = 2.0 + max(0, yas - 30) * 0.12

    egilim = rng.betavariate(1.6, 11)
    if yas < 30:
        egilim *= 1.5
    elif yas >= 65:
        egilim *= 0.7
    if rng.random() < 0.06:
        egilim = rng.uniform(0.45, 0.8)

    if gozlenen:
        p_tamam = gozlenen["tamam"]
        p_gelmedi = gozlenen["gelmedi"]
        p_iptal = gozlenen["iptal"]
        son_gelmedi_tarihi = gozlenen["son_gelmedi_tarihi"]

        if p_gelmedi > 0:
            egilim = max(egilim, rng.uniform(0.32, 0.72))
        elif p_tamam >= 2:
            egilim *= 0.65
        egilim = min(0.9, max(0.01, egilim))

        eski_toplam = poisson(beklenen, rng)
        eski_noshow = binom(eski_toplam, egilim, rng)
        eski_kalan = eski_toplam - eski_noshow
        eski_iptal = binom(eski_kalan, 0.12, rng)
        eski_gelinen = eski_kalan - eski_iptal

        gelinen = eski_gelinen + p_tamam
        iptal = eski_iptal + p_iptal
        no_show = eski_noshow + p_gelmedi
        toplam = gelinen + iptal + no_show
        son_12_ay_no_show = binom(eski_noshow, 0.55, rng) + p_gelmedi
    else:
        egilim = min(0.9, max(0.01, egilim))
        toplam = poisson(beklenen, rng)
        no_show = binom(toplam, egilim, rng)
        kalan = toplam - no_show
        iptal = binom(kalan, 0.12, rng)
        gelinen = kalan - iptal
        son_12_ay_no_show = binom(no_show, 0.55, rng)
        son_gelmedi_tarihi = ""

    oran = round(no_show / toplam, 3) if toplam else 0.0
    if toplam == 0:
        risk = "Veri Yok"
    elif oran >= 0.30 or no_show >= 3:
        risk = "Yüksek"
    elif oran >= 0.10:
        risk = "Orta"
    else:
        risk = "Düşük"

    if son_gelmedi_tarihi:
        son_no_show_tarihi = son_gelmedi_tarihi
    elif son_12_ay_no_show:
        son_no_show_tarihi = rastgele_tarih(
            referans_tarih - timedelta(days=364), referans_tarih, rng
        ).isoformat()
    elif no_show:
        son_no_show_tarihi = rastgele_tarih(
            referans_tarih - timedelta(days=730), referans_tarih - timedelta(days=366), rng
        ).isoformat()
    else:
        son_no_show_tarihi = ""

    return {
        "hasta_id": hasta["hasta_id"],
        "yas": yas,
        "cinsiyet": hasta["cinsiyet"],
        "toplam_randevu_24ay": toplam,
        "gelinen_randevu": gelinen,
        "zamaninda_iptal": iptal,
        "no_show_sayisi": no_show,
        "son_12_ay_no_show": son_12_ay_no_show,
        "no_show_orani": oran,
        "son_no_show_tarihi": son_no_show_tarihi,
        "no_show_risk_sinifi": risk,
    }


def csv_yaz(yol, satirlar, alanlar):
    with open(yol, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=alanlar)
        w.writeheader()
        if satirlar:
            w.writerows(satirlar)


def sqlite_yaz(yol, sikayetler, gecmis):
    con = sqlite3.connect(yol)
    con.execute("PRAGMA foreign_keys = ON")
    cur = con.cursor()

    hastalar_mevcut = (
        cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='hastalar'").fetchone()
        is not None
    )

    cur.execute("DROP INDEX IF EXISTS ix_sikayetler_hasta")
    cur.execute("DROP INDEX IF EXISTS ix_sikayetler_poliklinik")
    cur.execute("DROP TABLE IF EXISTS sikayetler")
    cur.execute("DROP TABLE IF EXISTS hasta_noshow_gecmisi")

    fk_hastalar_noshow = (
        ",\n            FOREIGN KEY (hasta_id) REFERENCES hastalar (hasta_id)"
        if hastalar_mevcut else ""
    )
    cur.execute(
        f"""
        CREATE TABLE hasta_noshow_gecmisi (
            hasta_id TEXT PRIMARY KEY,
            yas INTEGER NOT NULL,
            cinsiyet TEXT NOT NULL CHECK (cinsiyet IN ('K', 'E')),
            toplam_randevu_24ay INTEGER NOT NULL,
            gelinen_randevu INTEGER NOT NULL,
            zamaninda_iptal INTEGER NOT NULL,
            no_show_sayisi INTEGER NOT NULL,
            son_12_ay_no_show INTEGER NOT NULL,
            no_show_orani REAL NOT NULL,
            son_no_show_tarihi TEXT NOT NULL,
            no_show_risk_sinifi TEXT NOT NULL{fk_hastalar_noshow}
        )
        """
    )

    fk_hastalar_sikayet = (
        ",\n            FOREIGN KEY (hasta_id) REFERENCES hastalar (hasta_id)"
        if hastalar_mevcut else ""
    )
    cur.execute(
        f"""
        CREATE TABLE sikayetler (
            sikayet_id TEXT PRIMARY KEY,
            hasta_id TEXT NOT NULL,
            tarih_saat TEXT NOT NULL,
            kanal TEXT NOT NULL,
            sikayet_metni TEXT NOT NULL,
            hedef_poliklinik TEXT NOT NULL,
            aciliyet_seviyesi INTEGER NOT NULL,
            aciliyet_etiketi TEXT NOT NULL,
            FOREIGN KEY (hasta_id) REFERENCES hasta_noshow_gecmisi (hasta_id){fk_hastalar_sikayet}
        )
        """
    )

    cur.execute("CREATE INDEX ix_sikayetler_hasta ON sikayetler (hasta_id)")
    cur.execute("CREATE INDEX ix_sikayetler_poliklinik ON sikayetler (hedef_poliklinik)")

    if gecmis:
        cur.executemany(
            f"INSERT INTO hasta_noshow_gecmisi ({', '.join(NOSHOW_ALANLARI)}) "
            f"VALUES ({', '.join(':' + k for k in NOSHOW_ALANLARI)})",
            gecmis,
        )

    if sikayetler:
        cur.executemany(
            f"INSERT INTO sikayetler ({', '.join(SIKAYET_ALANLARI)}) "
            f"VALUES ({', '.join(':' + k for k in SIKAYET_ALANLARI)})",
            sikayetler,
        )

    con.commit()
    con.close()


def main():
    ap = argparse.ArgumentParser(description="MHRS Çekirdek 2 - Şikayet ve No-Show veri seti üretici")
    ap.add_argument("--hasta-sayisi", type=int, default=1000)
    ap.add_argument("--sikayet-sayisi", type=int, default=3000)
    ap.add_argument("--acil-orani", type=float, default=0.05, help="Acil vaka oranı (varsayılan 0.05)")
    ap.add_argument("--hastalar", help="Çekirdek 1 hasta CSV dosyası (hasta_id sütunu zorunlu)")
    ap.add_argument("--randevular", help="Çekirdek 1 randevu CSV dosyası (no-show geçmişi korelasyonu için)")
    ap.add_argument("--referans-tarih", help="Tekrarlanabilirlik için sabit referans tarih (YYYY-MM-DD)")
    ap.add_argument("--cikti", default=".", help="Çıktı klasörü")
    ap.add_argument("--seed", type=int, default=42, help="Tekrarlanabilirlik için rastgelelik tohumu")
    ap.add_argument("--sqlite", action="store_true", help="Ayrıca SQLite veritabanı üret")
    ap.add_argument("--db", help="Hedef SQLite veritabanı yolu (örn. mevcut mhrs_modul1.db içine yazar)")
    args = ap.parse_args()

    referans_dt = (
        datetime.strptime(args.referans_tarih, "%Y-%m-%d").replace(hour=12, minute=0)
        if args.referans_tarih
        else datetime.now().replace(second=0, microsecond=0)
    )
    referans_tarih = referans_dt.date()

    rng = random.Random(args.seed)
    os.makedirs(args.cikti, exist_ok=True)

    hastalar = hastalari_yukle(args.hastalar, rng) if args.hastalar else hastalari_uret(args.hasta_sayisi, rng)
    randevu_ozeti = randevu_ozeti_yukle(args.randevular, referans_tarih) if args.randevular else {}

    gecmis = [
        noshow_gecmisi_uret(h, rng, referans_tarih, randevu_ozeti.get(h["hasta_id"]))
        for h in hastalar
    ]

    gecici_sikayetler = []
    for _ in range(args.sikayet_sayisi):
        h = rng.choice(hastalar)
        metin, poliklinik, aciliyet = sikayet_uret(h, rng, args.acil_orani)
        zaman = referans_dt - timedelta(
            days=rng.randint(0, 365), hours=rng.randint(0, 23), minutes=rng.randint(0, 59)
        )
        gecici_sikayetler.append(
            {
                "hasta_id": h["hasta_id"],
                "tarih_saat": zaman.strftime("%Y-%m-%d %H:%M"),
                "kanal": rng.choice(KANALLAR),
                "sikayet_metni": metin,
                "hedef_poliklinik": poliklinik,
                "aciliyet_seviyesi": aciliyet,
                "aciliyet_etiketi": ACILIYET_ETIKET[aciliyet],
            }
        )

    gecici_sikayetler.sort(key=lambda s: s["tarih_saat"])
    sikayetler = [{"sikayet_id": f"S{i:06d}", **s} for i, s in enumerate(gecici_sikayetler, start=1)]

    sikayet_csv = os.path.join(args.cikti, "sikayetler.csv")
    noshow_csv = os.path.join(args.cikti, "hasta_noshow_gecmisi.csv")
    csv_yaz(sikayet_csv, sikayetler, SIKAYET_ALANLARI)
    csv_yaz(noshow_csv, gecmis, NOSHOW_ALANLARI)

    db_yolu = None
    if args.db:
        db_yolu = args.db
    elif args.sqlite:
        db_yolu = os.path.join(args.cikti, "mhrs_cekirdek2.db")

    if db_yolu:
        db_dir = os.path.dirname(db_yolu)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        sqlite_yaz(db_yolu, sikayetler, gecmis)

    print(f"Çekirdek 2 tamamlandı: {len(gecmis)} hasta no-show kaydı, {len(sikayetler)} şikayet üretildi.")
    print("Poliklinik dağılımı:")
    for p, n in Counter(s["hedef_poliklinik"] for s in sikayetler).most_common():
        print(f"  {p:<30} {n}")
    print("Aciliyet:", dict(Counter(s["aciliyet_etiketi"] for s in sikayetler)))
    print("No-show risk sınıfı:", dict(Counter(g["no_show_risk_sinifi"] for g in gecmis)))
    toplam_r = sum(g["toplam_randevu_24ay"] for g in gecmis)
    toplam_ns = sum(g["no_show_sayisi"] for g in gecmis)
    print(f"Genel no-show oranı: %{100 * toplam_ns / max(toplam_r, 1):.1f}")
    if db_yolu:
        print(f"SQLite: {os.path.abspath(db_yolu)}")
    print(f"Çıktılar: {os.path.abspath(args.cikti)}")


if __name__ == "__main__":
    main()
