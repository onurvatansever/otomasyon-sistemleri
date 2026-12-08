"""
MHRS Projesi - Modül 1 Birleşik Çalıştırıcı
Çekirdek 1 ve Çekirdek 2 betiklerini uyumlu kimliklerle sırayla çalıştırır,
5 tabloyu tek bir SQLite veritabanında (mhrs_modul1.db) birleştirir ve QA denetimi yapar.
"""

import argparse
import os
import subprocess
import sys


def main():
    ap = argparse.ArgumentParser(description="MHRS Modül 1 - Çekirdek 1 ve Çekirdek 2 birleşik çalıştırıcı")
    ap.add_argument("--hasta-sayisi", type=int, default=1000, help="Üretilecek hasta sayısı (varsayılan: 1000)")
    ap.add_argument("--randevu-sayisi", type=int, default=2000, help="Üretilecek randevu sayısı (varsayılan: 2000)")
    ap.add_argument("--sikayet-sayisi", type=int, default=3000, help="Üretilecek şikayet sayısı (varsayılan: 3000)")
    ap.add_argument("--seed", type=int, default=42, help="Rastgelelik tohumu (varsayılan: 42)")
    ap.add_argument("--referans-tarih", help="Tam tekrarlanabilirlik için sabit referans tarih (YYYY-MM-DD)")
    ap.add_argument("--cikti", default=".", help="Çıktı klasörü (varsayılan: .)")
    ap.add_argument("--qa-atla", action="store_true", help="Otomatik QA veri kalitesi kontrolünü atla")
    args = ap.parse_args()

    kok_dizin = os.path.dirname(os.path.abspath(__file__))
    c1_betik = os.path.join(kok_dizin, "modul1_cekirdek1.py")
    c2_betik = os.path.join(kok_dizin, "modul1_cekirdek2.py")
    qa_betik = os.path.join(kok_dizin, "modul1_qa.py")

    cikti_dizini = os.path.abspath(args.cikti)
    os.makedirs(cikti_dizini, exist_ok=True)
    hastalar_csv = os.path.join(cikti_dizini, "hastalar.csv")
    randevular_csv = os.path.join(cikti_dizini, "randevular.csv")
    db_yolu = os.path.join(cikti_dizini, "mhrs_modul1.db")

    ref_args = ["--referans-tarih", args.referans_tarih] if args.referans_tarih else []

    print("=== [1/3] Çekirdek 1 çalıştırılıyor ===")
    subprocess.run(
        [
            sys.executable,
            c1_betik,
            "--hasta-sayisi", str(args.hasta_sayisi),
            "--randevu-sayisi", str(args.randevu_sayisi),
            "--seed", str(args.seed),
            "--cikti", cikti_dizini,
            "--db", db_yolu,
            *ref_args,
        ],
        check=True,
    )

    print("\n=== [2/3] Çekirdek 2 çalıştırılıyor ===")
    subprocess.run(
        [
            sys.executable,
            c2_betik,
            "--hastalar", hastalar_csv,
            "--randevular", randevular_csv,
            "--sikayet-sayisi", str(args.sikayet_sayisi),
            "--seed", str(args.seed),
            "--cikti", cikti_dizini,
            "--db", db_yolu,
            *ref_args,
        ],
        check=True,
    )

    if not args.qa_atla:
        print("\n=== [3/3] QA veri kalitesi denetimi çalıştırılıyor ===")
        subprocess.run(
            [
                sys.executable,
                qa_betik,
                "--cikti", cikti_dizini,
                "--db", db_yolu,
                *ref_args,
            ],
            check=True,
        )

    print(f"\nTamamlandı! Tüm Modül 1 çıktıları hazır: {cikti_dizini}")


if __name__ == "__main__":
    main()
