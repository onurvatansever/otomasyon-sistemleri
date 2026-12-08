"""
MHRS Projesi - Modül 1: Veri Yönetimi ve Sentetik Veri Ekibi
Çekirdek 1: Hasta, doktor ve randevu tablolarını (CSV / SQLite) üreten temel Python kodu.

KVKK uyumlu: Gerçek kişi verisi kullanılmaz; ad-soyad ve telefon gibi doğrudan
tanımlayıcılar tutulmaz. Hastalar yalnızca anonim kimliklerle (H00001, ...) temsil edilir.
Yalnızca Python standart kütüphanesi kullanır.
"""

import argparse
import csv
import os
import random
import sqlite3
from datetime import datetime, timedelta

from modul1_sabitler import (
    DOKTORLAR,
    ILLER,
    IL_AGIRLIKLARI,
    POLIKLINIK_DOKTORLARI,
    POLIKLINIK_LISTESI,
    SAAT_DILIMLERI,
)

SABAH_SAATLERI = [s for s in SAAT_DILIMLERI if s[0] == "Sabah"]
OGLEDEN_SONRA_SAATLERI = [s for s in SAAT_DILIMLERI if s[0] == "Öğleden Sonra"]

GECMIS_DURUMLAR = [
    ("Tamamlandı", "Onaylandı"),
    ("Gelmedi", "Onaylandı"),
    ("İptal Edildi", "İptal - Hasta İsteği"),
    ("İptal Edildi", "İptal - 2 Saat Onay Süresi Doldu"),
]

GELECEK_DURUMLAR = [
    ("Onaylandı", "Onaylandı"),
    ("Beklemede", "Beklemede"),
    ("İptal Edildi", "İptal - Hasta İsteği"),
    ("İptal Edildi", "İptal - 2 Saat Onay Süresi Doldu"),
]

HASTA_ALANLARI = ["hasta_id", "yas", "cinsiyet", "sehir", "tercih_zaman"]
DOKTOR_ALANLARI = [
    "doktor_id",
    "doktor_adi",
    "poliklinik",
    "calisma_gunleri",
    "baslangic_saati",
    "bitis_saati",
]
RANDEVU_ALANLARI = [
    "randevu_id",
    "hasta_id",
    "doktor_id",
    "poliklinik",
    "doktor",
    "randevu_tarihi",
    "saat",
    "zaman_dilimi",
    "durum",
    "onay_durumu",
]


def hasta_uret(adet=1000, rng=None):
    """KVKK uyumlu, Türkiye il nüfus dağılımına göre ağırlıklı anonim hasta üretir."""
    rng = rng or random.Random(42)
    hastalar = []
    for i in range(1, adet + 1):
        yas = int(min(90, max(18, round(rng.gauss(47, 17)))))
        cinsiyet = rng.choice(["K", "E"])
        sehir = rng.choices(ILLER, weights=IL_AGIRLIKLARI, k=1)[0]
        tercih_zaman = rng.choice(["Sabah", "Öğleden Sonra", "Farketmez"])
        hastalar.append(
            {
                "hasta_id": f"H{i:05d}",
                "yas": yas,
                "cinsiyet": cinsiyet,
                "sehir": sehir,
                "tercih_zaman": tercih_zaman,
            }
        )
    return hastalar


def _saat_sec(tercih_zaman, rng):
    if tercih_zaman == "Sabah" and rng.random() < 0.80:
        return rng.choice(SABAH_SAATLERI)
    if tercih_zaman == "Öğleden Sonra" and rng.random() < 0.80:
        return rng.choice(OGLEDEN_SONRA_SAATLERI)
    return rng.choice(SAAT_DILIMLERI)


def _hasta_egilimleri_olustur(hastalar, rng):
    """Her hasta için demografiye dayalı içsel no-show eğilimi üretir."""
    egilimler = {}
    for h in hastalar:
        egilim = rng.betavariate(1.6, 11)
        yas = h["yas"]
        if yas < 30:
            egilim *= 1.5
        elif yas >= 65:
            egilim *= 0.7
        if rng.random() < 0.06:
            egilim = rng.uniform(0.45, 0.80)
        egilimler[h["hasta_id"]] = min(0.85, max(0.02, egilim))
    return egilimler


def randevu_uret(hastalar, adet=2000, rng=None, referans_dt=None):
    """Hafta içi günler için çakışmasız, doktor_id ilişkili ve no-show duyarlı randevular üretir."""
    rng = rng or random.Random(42)
    if adet <= 0 or not hastalar:
        return []

    simdi = referans_dt or datetime.now()
    bugun = simdi.date()
    baslangic = bugun - timedelta(days=15)
    musait_gunler = [
        baslangic + timedelta(days=g)
        for g in range(31)
        if (baslangic + timedelta(days=g)).weekday() < 5
    ]

    tum_poliklinikler = list(POLIKLINIK_LISTESI)
    erkek_poliklinikler = [p for p in tum_poliklinikler if p != "Kadın Hastalıkları ve Doğum"]
    hasta_egilim = _hasta_egilimleri_olustur(hastalar, rng)

    dolu_doktor_slotlari = set()
    dolu_hasta_slotlari = set()
    gecici_randevular = []

    deneme = 0
    max_deneme = max(adet * 20, 10000)

    while len(gecici_randevular) < adet:
        deneme += 1
        if deneme > max_deneme:
            raise RuntimeError(
                f"Slot kapasitesi doldu: {adet} randevu için {max_deneme} denemede "
                f"yalnızca {len(gecici_randevular)} randevu üretilebildi."
            )

        hasta = rng.choice(hastalar)
        uygun_poliklinikler = erkek_poliklinikler if hasta["cinsiyet"] == "E" else tum_poliklinikler
        poliklinik = rng.choice(uygun_poliklinikler)
        doktor_bilgi = rng.choice(POLIKLINIK_DOKTORLARI[poliklinik])

        randevu_gunu = rng.choice(musait_gunler)
        randevu_tarihi = randevu_gunu.isoformat()
        zaman_dilimi, saat = _saat_sec(hasta["tercih_zaman"], rng)

        egilim = hasta_egilim[hasta["hasta_id"]]
        randevu_dt = datetime.strptime(f"{randevu_tarihi} {saat}", "%Y-%m-%d %H:%M")

        if randevu_dt < simdi:
            agirliklar = [
                (1.0 - egilim) * 0.80,  # Tamamlandı
                egilim,                  # Gelmedi
                (1.0 - egilim) * 0.12,  # İptal - Hasta İsteği
                (1.0 - egilim) * 0.08,  # İptal - 2 Saat Onay Süresi Doldu
            ]
            durum, onay_durumu = rng.choices(GECMIS_DURUMLAR, weights=agirliklar, k=1)[0]
        else:
            iptal_ek = min(0.15, egilim * 0.18)
            agirliklar = [
                max(0.25, 0.50 - iptal_ek * 0.6),  # Onaylandı
                max(0.15, 0.30 - iptal_ek * 0.4),  # Beklemede
                0.12 + iptal_ek * 0.6,             # İptal - Hasta İsteği
                0.08 + iptal_ek * 0.4,             # İptal - 2 Saat Onay Süresi Doldu
            ]
            durum, onay_durumu = rng.choices(GELECEK_DURUMLAR, weights=agirliklar, k=1)[0]

        if durum != "İptal Edildi":
            doktor_slot = (doktor_bilgi["doktor_id"], randevu_tarihi, saat)
            hasta_slot = (hasta["hasta_id"], randevu_tarihi, saat)
            if doktor_slot in dolu_doktor_slotlari or hasta_slot in dolu_hasta_slotlari:
                continue
            dolu_doktor_slotlari.add(doktor_slot)
            dolu_hasta_slotlari.add(hasta_slot)

        gecici_randevular.append(
            {
                "hasta_id": hasta["hasta_id"],
                "doktor_id": doktor_bilgi["doktor_id"],
                "poliklinik": poliklinik,
                "doktor": doktor_bilgi["doktor_adi"],
                "randevu_tarihi": randevu_tarihi,
                "saat": saat,
                "zaman_dilimi": zaman_dilimi,
                "durum": durum,
                "onay_durumu": onay_durumu,
            }
        )

    gecici_randevular.sort(key=lambda r: (r["randevu_tarihi"], r["saat"], r["doktor_id"]))
    return [{"randevu_id": f"R{i:06d}", **r} for i, r in enumerate(gecici_randevular, start=1)]


def csv_kaydet(dosya_adi, satirlar, alanlar):
    with open(dosya_adi, mode="w", newline="", encoding="utf-8-sig") as f:
        yazici = csv.DictWriter(f, fieldnames=alanlar)
        yazici.writeheader()
        if satirlar:
            yazici.writerows(satirlar)


def sqlite_kaydet(db_adi, hastalar, doktorlar, randevular):
    conn = sqlite3.connect(db_adi)
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()

    cur.execute("DROP INDEX IF EXISTS ux_doktor_slot")
    cur.execute("DROP INDEX IF EXISTS ux_hasta_slot")
    cur.execute("DROP TABLE IF EXISTS randevular")
    cur.execute("DROP TABLE IF EXISTS sikayetler")
    cur.execute("DROP TABLE IF EXISTS hasta_noshow_gecmisi")
    cur.execute("DROP TABLE IF EXISTS doktorlar")
    cur.execute("DROP TABLE IF EXISTS hastalar")

    cur.execute(
        """
        CREATE TABLE hastalar (
            hasta_id TEXT PRIMARY KEY,
            yas INTEGER NOT NULL,
            cinsiyet TEXT NOT NULL CHECK (cinsiyet IN ('K', 'E')),
            sehir TEXT NOT NULL,
            tercih_zaman TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE doktorlar (
            doktor_id TEXT PRIMARY KEY,
            doktor_adi TEXT NOT NULL,
            poliklinik TEXT NOT NULL,
            calisma_gunleri TEXT NOT NULL,
            baslangic_saati TEXT NOT NULL,
            bitis_saati TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE randevular (
            randevu_id TEXT PRIMARY KEY,
            hasta_id TEXT NOT NULL,
            doktor_id TEXT NOT NULL,
            poliklinik TEXT NOT NULL,
            doktor TEXT NOT NULL,
            randevu_tarihi TEXT NOT NULL,
            saat TEXT NOT NULL,
            zaman_dilimi TEXT NOT NULL,
            durum TEXT NOT NULL,
            onay_durumu TEXT NOT NULL,
            FOREIGN KEY (hasta_id) REFERENCES hastalar (hasta_id),
            FOREIGN KEY (doktor_id) REFERENCES doktorlar (doktor_id)
        )
        """
    )

    cur.execute(
        """
        CREATE UNIQUE INDEX ux_doktor_slot
        ON randevular (doktor_id, randevu_tarihi, saat)
        WHERE durum != 'İptal Edildi'
        """
    )
    cur.execute(
        """
        CREATE UNIQUE INDEX ux_hasta_slot
        ON randevular (hasta_id, randevu_tarihi, saat)
        WHERE durum != 'İptal Edildi'
        """
    )

    if hastalar:
        cur.executemany(
            """
            INSERT INTO hastalar (hasta_id, yas, cinsiyet, sehir, tercih_zaman)
            VALUES (:hasta_id, :yas, :cinsiyet, :sehir, :tercih_zaman)
            """,
            hastalar,
        )

    if doktorlar:
        cur.executemany(
            """
            INSERT INTO doktorlar (
                doktor_id, doktor_adi, poliklinik,
                calisma_gunleri, baslangic_saati, bitis_saati
            )
            VALUES (
                :doktor_id, :doktor_adi, :poliklinik,
                :calisma_gunleri, :baslangic_saati, :bitis_saati
            )
            """,
            doktorlar,
        )

    if randevular:
        cur.executemany(
            """
            INSERT INTO randevular (
                randevu_id, hasta_id, doktor_id, poliklinik, doktor,
                randevu_tarihi, saat, zaman_dilimi, durum, onay_durumu
            )
            VALUES (
                :randevu_id, :hasta_id, :doktor_id, :poliklinik, :doktor,
                :randevu_tarihi, :saat, :zaman_dilimi, :durum, :onay_durumu
            )
            """,
            randevular,
        )

    conn.commit()
    conn.close()


def main():
    ap = argparse.ArgumentParser(description="MHRS Çekirdek 1 - Anonim hasta, doktor ve randevu veri seti üretici")
    ap.add_argument("--hasta-sayisi", type=int, default=1000, help="Üretilecek hasta sayısı")
    ap.add_argument("--randevu-sayisi", type=int, default=2000, help="Üretilecek randevu sayısı")
    ap.add_argument("--seed", type=int, default=42, help="Tekrarlanabilirlik için rastgelelik tohumu")
    ap.add_argument("--referans-tarih", help="Tekrarlanabilirlik için sabit referans tarih (YYYY-MM-DD)")
    ap.add_argument("--cikti", default=".", help="Çıktı klasörü")
    ap.add_argument("--db", default="mhrs_modul1.db", help="SQLite veritabanı dosya adı veya yolu")
    args = ap.parse_args()

    referans_dt = (
        datetime.strptime(args.referans_tarih, "%Y-%m-%d").replace(hour=12, minute=0)
        if args.referans_tarih
        else datetime.now()
    )

    rng = random.Random(args.seed)
    os.makedirs(args.cikti, exist_ok=True)

    hastalar = hasta_uret(adet=args.hasta_sayisi, rng=rng)
    randevular = randevu_uret(hastalar, adet=args.randevu_sayisi, rng=rng, referans_dt=referans_dt)

    hastalar_csv = os.path.join(args.cikti, "hastalar.csv")
    doktorlar_csv = os.path.join(args.cikti, "doktorlar.csv")
    randevular_csv = os.path.join(args.cikti, "randevular.csv")
    db_yolu = args.db if os.path.isabs(args.db) or os.path.dirname(args.db) else os.path.join(args.cikti, args.db)
    db_dir = os.path.dirname(db_yolu)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    csv_kaydet(hastalar_csv, hastalar, HASTA_ALANLARI)
    csv_kaydet(doktorlar_csv, DOKTORLAR, DOKTOR_ALANLARI)
    csv_kaydet(randevular_csv, randevular, RANDEVU_ALANLARI)
    sqlite_kaydet(db_yolu, hastalar, DOKTORLAR, randevular)

    print(
        f"Çekirdek 1 tamamlandı: {len(hastalar)} hasta, {len(DOKTORLAR)} doktor, "
        f"{len(randevular)} randevu üretildi."
    )
    print(f"Çıktılar: {hastalar_csv}, {doktorlar_csv}, {randevular_csv}, {db_yolu}")


if __name__ == "__main__":
    main()
