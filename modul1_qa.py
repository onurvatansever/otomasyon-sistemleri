"""
MHRS Projesi - Modül 1 Veri Kalitesi ve Bütünlük Denetimi (QA)
Çekirdek 1 ve Çekirdek 2 çıktılarının KVKK, şema, normalizasyon ve istatistiksel
tutarlılık kurallarına uygunluğunu doğrular (Bonus 1 temeli).
"""

import argparse
import csv
import os
import sqlite3
import sys
from datetime import datetime

from modul1_cekirdek2 import ACIL_SURELER, SURELER, SURESIZ_BELIRTILER, tr_kucuk
from modul1_sabitler import DOKTORLAR, ILLER, POLIKLINIK_LISTESI


def _csv_oku(yol):
    with open(yol, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def denetle(cikti_dizini=".", db_yolu=None, referans_dt=None):
    if db_yolu is None:
        db_yolu = os.path.join(cikti_dizini, "mhrs_modul1.db")
    simdi = referans_dt or datetime.now()
    ref_iso = simdi.date().isoformat()

    sonuclar = []

    def ekle(ad, kosul, detay=""):
        sonuclar.append((ad, bool(kosul), detay))

    con = sqlite3.connect(db_yolu)
    con.execute("PRAGMA foreign_keys = ON")

    # 1. Foreign Key bütünlüğü
    fk_hatalari = con.execute("PRAGMA foreign_key_check").fetchall()
    ekle("1. Foreign Key Bütünlüğü", fk_hatalari == [], f"Hata sayısı={len(fk_hatalari)}")

    # 2. CSV <-> SQLite satır sayısı eşleşmesi
    tablolar = ["hastalar", "doktorlar", "randevular", "sikayetler", "hasta_noshow_gecmisi"]
    sayim_detay = []
    sayim_ok = True
    for t in tablolar:
        db_n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        csv_n = len(_csv_oku(os.path.join(cikti_dizini, f"{t}.csv")))
        if db_n != csv_n or db_n == 0:
            sayim_ok = False
        sayim_detay.append(f"{t}={db_n}/{csv_n}")
    ekle("2. CSV <-> SQLite Satır Eşleşmesi", sayim_ok, ", ".join(sayim_detay))

    # 3. KVKK PII kontrolü
    h_kolonlar = {r[1] for r in con.execute("PRAGMA table_info(hastalar)").fetchall()}
    yasakli = {"ad_soyad", "telefon", "tc_kimlik", "email"} & h_kolonlar
    ekle("3. KVKK PII Temizliği", len(yasakli) == 0, f"Yasaklı sütunlar={sorted(yasakli)}")

    # 4. Poliklinik ve doktor normalizasyonu
    dok_tablo = {
        r[0]: (r[1], r[2])
        for r in con.execute("SELECT doktor_id, doktor_adi, poliklinik FROM doktorlar").fetchall()
    }
    dok_uyum = len(dok_tablo) == len(DOKTORLAR)
    for did, dok_adi, pol in con.execute(
        "SELECT doktor_id, doktor, poliklinik FROM randevular"
    ).fetchall():
        if dok_tablo.get(did) != (dok_adi, pol):
            dok_uyum = False
            break
    r_pols = {r[0] for r in con.execute("SELECT DISTINCT poliklinik FROM randevular").fetchall()}
    s_pols = {r[0] for r in con.execute("SELECT DISTINCT hedef_poliklinik FROM sikayetler").fetchall()}
    pol_uyum = r_pols == set(POLIKLINIK_LISTESI) and r_pols == (s_pols - {"Acil Servis"})
    ekle(
        "4. Poliklinik & Doktor Normalizasyonu",
        dok_uyum and pol_uyum,
        f"Doktor={len(dok_tablo)}/24, Poliklinik={len(r_pols)}/12",
    )

    # 5. Randevu bütünlüğü (hafta içi, slot çakışması, tarih-durum uyumu)
    randevular = con.execute(
        "SELECT randevu_id, hasta_id, doktor_id, randevu_tarihi, saat, durum FROM randevular"
    ).fetchall()
    doktor_slots = set()
    hasta_slots = set()
    hafta_sonu = 0
    cakisma = 0
    tarih_durum_hata = 0
    for _, hid, did, tarih, saat, durum in randevular:
        dt = datetime.strptime(f"{tarih} {saat}", "%Y-%m-%d %H:%M")
        if dt.weekday() >= 5:
            hafta_sonu += 1
        if dt < simdi and durum in ("Beklemede", "Onaylandı"):
            tarih_durum_hata += 1
        if dt >= simdi and durum in ("Tamamlandı", "Gelmedi"):
            tarih_durum_hata += 1
        if durum != "İptal Edildi":
            if (did, tarih, saat) in doktor_slots or (hid, tarih, saat) in hasta_slots:
                cakisma += 1
            doktor_slots.add((did, tarih, saat))
            hasta_slots.add((hid, tarih, saat))
    ekle(
        "5. Randevu Takvim & Slot Bütünlüğü",
        hafta_sonu == 0 and cakisma == 0 and tarih_durum_hata == 0,
        f"hafta_sonu={hafta_sonu}, cakisma={cakisma}, tarih_durum_hata={tarih_durum_hata}",
    )

    # 6. Klinik ve demografik kurallar
    erkek_kadin_dogum = con.execute(
        """
        SELECT COUNT(*) FROM randevular r JOIN hastalar h ON r.hasta_id = h.hasta_id
        WHERE r.poliklinik = 'Kadın Hastalıkları ve Doğum' AND h.cinsiyet = 'E'
        """
    ).fetchone()[0] + con.execute(
        """
        SELECT COUNT(*) FROM sikayetler s JOIN hastalar h ON s.hasta_id = h.hasta_id
        WHERE s.hedef_poliklinik = 'Kadın Hastalıkları ve Doğum' AND h.cinsiyet = 'E'
        """
    ).fetchone()[0]
    yas_uyumsuz = con.execute(
        """
        SELECT COUNT(*) FROM sikayetler s JOIN hastalar h ON s.hasta_id = h.hasta_id
        WHERE h.yas > 48 AND (LOWER(s.sikayet_metni) LIKE '%hamilelik%' OR LOWER(s.sikayet_metni) LIKE '%adet%')
        """
    ).fetchone()[0]
    tum_sureler = [tr_kucuk(s) for s in (SURELER + ACIL_SURELER)]
    suresiz_kucuk = [tr_kucuk(b) for b in SURESIZ_BELIRTILER]
    uyumsuz_sure = 0
    for (metin,) in con.execute("SELECT sikayet_metni FROM sikayetler").fetchall():
        m = tr_kucuk(metin)
        for b in suresiz_kucuk:
            for sr in tum_sureler:
                if f"{sr} {b}" in m:
                    uyumsuz_sure += 1
    ekle(
        "6. Klinik & Demografik Kurallar",
        erkek_kadin_dogum == 0 and yas_uyumsuz == 0 and uyumsuz_sure == 0,
        f"erkek_jinekoloji={erkek_kadin_dogum}, yas>48_hamilelik/adet={yas_uyumsuz}, uyumsuz_sure={uyumsuz_sure}",
    )

    # 7. Kronolojik ID sırası
    r_ids = con.execute("SELECT randevu_id, randevu_tarihi, saat FROM randevular ORDER BY randevu_id").fetchall()
    s_ids = con.execute("SELECT sikayet_id, tarih_saat FROM sikayetler ORDER BY sikayet_id").fetchall()
    r_kron = [r[0] for r in r_ids] == [f"R{i:06d}" for i in range(1, len(r_ids) + 1)] and [
        (r[1], r[2]) for r in r_ids
    ] == sorted((r[1], r[2]) for r in r_ids)
    s_kron = [s[0] for s in s_ids] == [f"S{i:06d}" for i in range(1, len(s_ids) + 1)] and [
        s[1] for s in s_ids
    ] == sorted(s[1] for s in s_ids)
    ekle("7. Kronolojik ID Sırası", r_kron and s_kron, f"randevu={r_kron}, sikayet={s_kron}")

    # 8. No-show aritmetiği ve randevular <-> hasta_noshow_gecmisi tutarlılığı
    aritmetik_hata = con.execute(
        """
        SELECT COUNT(*) FROM hasta_noshow_gecmisi
        WHERE gelinen_randevu + zamaninda_iptal + no_show_sayisi != toplam_randevu_24ay
           OR son_12_ay_no_show > no_show_sayisi
        """
    ).fetchone()[0]
    gozlem_hata = con.execute(
        """
        WITH r_ozet AS (
            SELECT
                hasta_id,
                SUM(CASE WHEN durum = 'Gelmedi' THEN 1 ELSE 0 END) AS r_gelmedi,
                SUM(CASE WHEN durum IN ('Tamamlandı', 'Gelmedi')
                           OR (durum = 'İptal Edildi' AND randevu_tarihi <= ?)
                    THEN 1 ELSE 0 END) AS r_gecmis_toplam
            FROM randevular
            GROUP BY hasta_id
        )
        SELECT COUNT(*)
        FROM r_ozet ro
        JOIN hasta_noshow_gecmisi ns ON ns.hasta_id = ro.hasta_id
        WHERE ns.no_show_sayisi < ro.r_gelmedi
           OR ns.toplam_randevu_24ay < ro.r_gecmis_toplam
        """,
        (ref_iso,),
    ).fetchone()[0]

    risk_oranlari = dict(
        con.execute(
            """
            SELECT
                ns.no_show_risk_sinifi,
                1.0 * SUM(CASE WHEN r.durum = 'Gelmedi' THEN 1 ELSE 0 END)
                    / COUNT(*) AS gelmedi_orani
            FROM randevular r
            JOIN hasta_noshow_gecmisi ns ON ns.hasta_id = r.hasta_id
            WHERE r.durum IN ('Tamamlandı', 'Gelmedi')
            GROUP BY ns.no_show_risk_sinifi
            """
        ).fetchall()
    )
    yuksek_oran = risk_oranlari.get("Yüksek", 0.0)
    dusuk_oran = risk_oranlari.get("Düşük", 0.0)
    korelasyon_ok = yuksek_oran > dusuk_oran
    ekle(
        "8. No-Show Aritmetik & Randevu Korelasyonu",
        aritmetik_hata == 0 and gozlem_hata == 0 and korelasyon_ok,
        f"aritmetik={aritmetik_hata}, gozlem={gozlem_hata}, "
        f"Gelmedi(Yüksek={yuksek_oran:.1%} vs Düşük={dusuk_oran:.1%})",
    )

    # 9. Şehir geçerliliği ve büyükşehir payı
    sehirler = [r[0] for r in con.execute("SELECT sehir FROM hastalar").fetchall()]
    gecerli_il = set(sehirler).issubset(set(ILLER))
    buyuksehir_pay = sum(1 for s in sehirler if s in ("İstanbul", "Ankara", "İzmir")) / len(sehirler)
    ekle(
        "9. İl Geçerliliği & Nüfus Ağırlığı",
        gecerli_il and buyuksehir_pay > 0.20,
        f"farklı_il={len(set(sehirler))}/81, İst+Ank+İzm=%{100 * buyuksehir_pay:.1f}",
    )

    con.close()
    return sonuclar


def main():
    ap = argparse.ArgumentParser(description="MHRS Modül 1 - Veri Kalitesi Denetimi (QA)")
    ap.add_argument("--cikti", default=".", help="CSV ve veritabanı klasörü")
    ap.add_argument("--db", default="mhrs_modul1.db", help="SQLite veritabanı adı veya yolu")
    ap.add_argument("--referans-tarih", help="Sabit referans tarih (YYYY-MM-DD)")
    args = ap.parse_args()

    db_yolu = (
        args.db
        if os.path.isabs(args.db) or os.path.dirname(args.db)
        else os.path.join(args.cikti, args.db)
    )
    referans_dt = (
        datetime.strptime(args.referans_tarih, "%Y-%m-%d").replace(hour=12, minute=0)
        if args.referans_tarih
        else None
    )

    sonuclar = denetle(cikti_dizini=args.cikti, db_yolu=db_yolu, referans_dt=referans_dt)
    hepsi_ok = True
    for ad, ok, detay in sonuclar:
        etiket = "GEÇTİ" if ok else "HATA"
        if not ok:
            hepsi_ok = False
        print(f"[{etiket}] {ad}: {detay}")

    sys.exit(0 if hepsi_ok else 1)


if __name__ == "__main__":
    main()
