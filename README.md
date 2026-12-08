# MHRS Projesi – Modül 1: Veri Yönetimi ve Sentetik Veri Ekibi

Bu proje, MHRS otomasyon sistemi için **KVKK uyumlu** sentetik hasta, doktor, randevu, şikayet ve geçmiş no-show verilerini üretir. Yalnızca Python standart kütüphanesi kullanır; ek paket kurulumu gerektirmez (Python 3.8+).

## KVKK Uyumluluğu

- Gerçek kişi verisi kullanılmaz.
- Ad-soyad, telefon ve T.C. Kimlik No gibi doğrudan tanımlayıcı alanlar tutulmaz.
- Hastalar yalnızca anonim kimliklerle (`H00001`, `H00002`, ...) temsil edilir.

## Dosya Yapısı

- `modul1_sabitler.py` — Ortak 81 il (nüfus ağırlıklı), 12 poliklinik, 24 normalize doktor ve çalışma saat dilimleri.
- `modul1_cekirdek1.py` — **Çekirdek 1:** Anonim hasta (`hastalar.csv`), doktor (`doktorlar.csv`) ve hafta içi çakışmasız randevu (`randevular.csv`, `mhrs_modul1.db`) tablolarını üretir.
- `modul1_cekirdek2.py` — **Çekirdek 2:** Şikayet metinleri (`sikayetler.csv`) ve hasta bazlı geçmiş no-show verilerini (`hasta_noshow_gecmisi.csv`) üretir. Tek başına veya `--hastalar` / `--randevular` / `--db` ile Çekirdek 1'e bağlı çalışabilir.
- `modul1_qa.py` — Üretilen tüm CSV ve SQLite çıktıları üzerinde KVKK, Foreign Key, slot çakışması ve korelasyon kontrollerini çalıştırır.
- `modul1_calistir.py` — Çekirdek 1, Çekirdek 2 ve QA denetimini sırayla çalıştırıp 5 tabloyu tek bir `mhrs_modul1.db` veritabanında birleştirir.
- `.gitignore` — Geçici Python dosyalarını dışlar (ekip içinde `.db` çakışmasını önlemek için `*.db` opsiyonu içerir).

## Çalıştırma

### 1. Birleşik Çalıştırma (Önerilen)

1000 hasta, 24 doktor, 2000 randevu ve 3000 şikayet üretir; QA doğrulamasını çalıştırır:

```bash
python modul1_calistir.py
```

Tam tekrarlanabilirlik (tarihten bağımsız aynı çıktı) için `--referans-tarih` kullanılabilir:

```bash
python modul1_calistir.py --referans-tarih 2026-12-08 --seed 42
```

### 2. Bağımsız Çalıştırma (Bağımsızlık İlkesi)

```bash
python modul1_cekirdek1.py --referans-tarih 2026-12-08
python modul1_cekirdek2.py --sqlite --referans-tarih 2026-12-08
```

Çekirdek 2'yi Çekirdek 1 çıktısına ve randevu no-show geçmişine bağlamak için:

```bash
python modul1_cekirdek2.py --hastalar hastalar.csv --randevular randevular.csv --db mhrs_modul1.db
python modul1_qa.py
```

## Üretilen Tablolar ve Şema

| Dosya / SQLite Tablosu | Açıklama |
|---|---|
| `hastalar.csv` / `hastalar` | Anonim hasta profili (`hasta_id`, `yas`, `cinsiyet`, `sehir`, `tercih_zaman`) — nüfus ağırlıklı 81 il |
| `doktorlar.csv` / `doktorlar` | 12 poliklinik için 24 normalize doktor ve çalışma saatleri (`doktor_id`, `doktor_adi`, `poliklinik`, `calisma_gunleri`, `baslangic_saati`, `bitis_saati`) |
| `randevular.csv` / `randevular` | Hafta içi çakışmasız randevular (`randevu_id`, `hasta_id`, `doktor_id`, `poliklinik`, `doktor`, `randevu_tarihi`, `saat`, `zaman_dilimi`, `durum`, `onay_durumu`; geçmişte `Tamamlandı` / `Gelmedi` / `İptal Edildi`) |
| `sikayetler.csv` / `sikayetler` | AI Triyaj için şikayet metinleri ve aciliyet etiketleri (12 poliklinik + `Acil Servis`) |
| `hasta_noshow_gecmisi.csv` / `hasta_noshow_gecmisi` | No-show tahmin modeli için 24 aylık randevu, iptal ve gelmeme özetleri (`randevular` tablosundaki `Gelmedi` gözlemleriyle tutarlı) |
