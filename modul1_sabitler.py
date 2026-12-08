"""
MHRS Projesi - Modül 1 Ortak Sabitler
81 il (nüfus ağırlıklı), 12 poliklinik, 24 doktor ve çalışma saat dilimleri.
"""

ILLER_AGIRLIKLI = [
    ("Adana", 2.7),
    ("Adıyaman", 0.7),
    ("Afyonkarahisar", 0.9),
    ("Ağrı", 0.6),
    ("Amasya", 0.4),
    ("Ankara", 6.8),
    ("Antalya", 3.2),
    ("Artvin", 0.2),
    ("Aydın", 1.4),
    ("Balıkesir", 1.5),
    ("Bilecik", 0.3),
    ("Bingöl", 0.3),
    ("Bitlis", 0.4),
    ("Bolu", 0.4),
    ("Burdur", 0.3),
    ("Bursa", 3.8),
    ("Çanakkale", 0.7),
    ("Çankırı", 0.2),
    ("Çorum", 0.6),
    ("Denizli", 1.2),
    ("Diyarbakır", 2.1),
    ("Edirne", 0.5),
    ("Elazığ", 0.7),
    ("Erzincan", 0.3),
    ("Erzurum", 0.9),
    ("Eskişehir", 1.1),
    ("Gaziantep", 2.5),
    ("Giresun", 0.5),
    ("Gümüşhane", 0.2),
    ("Hakkari", 0.3),
    ("Hatay", 1.8),
    ("Isparta", 0.5),
    ("Mersin", 2.3),
    ("İstanbul", 18.5),
    ("İzmir", 5.2),
    ("Kars", 0.3),
    ("Kastamonu", 0.5),
    ("Kayseri", 1.7),
    ("Kırklareli", 0.4),
    ("Kırşehir", 0.3),
    ("Kocaeli", 2.5),
    ("Konya", 2.7),
    ("Kütahya", 0.7),
    ("Malatya", 0.9),
    ("Manisa", 1.7),
    ("Kahramanmaraş", 1.3),
    ("Mardin", 1.0),
    ("Muğla", 1.2),
    ("Muş", 0.5),
    ("Nevşehir", 0.4),
    ("Niğde", 0.4),
    ("Ordu", 0.9),
    ("Rize", 0.4),
    ("Sakarya", 1.3),
    ("Samsun", 1.6),
    ("Siirt", 0.4),
    ("Sinop", 0.3),
    ("Sivas", 0.8),
    ("Tekirdağ", 1.4),
    ("Tokat", 0.7),
    ("Trabzon", 1.0),
    ("Tunceli", 0.1),
    ("Şanlıurfa", 2.6),
    ("Uşak", 0.4),
    ("Van", 1.3),
    ("Yozgat", 0.5),
    ("Zonguldak", 0.7),
    ("Aksaray", 0.5),
    ("Bayburt", 0.1),
    ("Karaman", 0.3),
    ("Kırıkkale", 0.3),
    ("Batman", 0.8),
    ("Şırnak", 0.7),
    ("Bartın", 0.2),
    ("Ardahan", 0.1),
    ("Iğdır", 0.2),
    ("Yalova", 0.4),
    ("Karabük", 0.3),
    ("Kilis", 0.2),
    ("Osmaniye", 0.7),
    ("Düzce", 0.5),
]

ILLER = [il for il, _ in ILLER_AGIRLIKLI]
IL_AGIRLIKLARI = [w for _, w in ILLER_AGIRLIKLI]

_DOKTOR_HAM = [
    ("D001", "Dr. Ahmet Yılmaz", "Dahiliye"),
    ("D002", "Dr. Elif Kaya", "Dahiliye"),
    ("D003", "Dr. Mehmet Demir", "Kardiyoloji"),
    ("D004", "Dr. Zeynep Çelik", "Kardiyoloji"),
    ("D005", "Dr. Kemal Öztürk", "Gastroenteroloji"),
    ("D006", "Dr. Seda Aksoy", "Gastroenteroloji"),
    ("D007", "Dr. Canan Aydın", "Göz Hastalıkları"),
    ("D008", "Dr. Burak Şahin", "Göz Hastalıkları"),
    ("D009", "Dr. Selin Arslan", "Kulak Burun Boğaz"),
    ("D010", "Dr. Emre Koç", "Kulak Burun Boğaz"),
    ("D011", "Dr. Hakan Yıldız", "Ortopedi"),
    ("D012", "Dr. Merve Özdemir", "Ortopedi"),
    ("D013", "Dr. Tarık Güneş", "Nöroloji"),
    ("D014", "Dr. Deniz Polat", "Nöroloji"),
    ("D015", "Dr. İrem Kılıç", "Dermatoloji"),
    ("D016", "Dr. Ozan Kurt", "Dermatoloji"),
    ("D017", "Dr. Murat Erdoğan", "Göğüs Hastalıkları"),
    ("D018", "Dr. Aslı Çetin", "Göğüs Hastalıkları"),
    ("D019", "Dr. Serkan Taş", "Üroloji"),
    ("D020", "Dr. Cenk Acar", "Üroloji"),
    ("D021", "Dr. Yasemin Doğan", "Kadın Hastalıkları ve Doğum"),
    ("D022", "Dr. Pınar Bulut", "Kadın Hastalıkları ve Doğum"),
    ("D023", "Dr. Barış Yüksel", "Psikiyatri"),
    ("D024", "Dr. Meltem Eren", "Psikiyatri"),
]

DOKTORLAR = [
    {
        "doktor_id": did,
        "doktor_adi": ad,
        "poliklinik": pol,
        "calisma_gunleri": "Pazartesi-Cuma",
        "baslangic_saati": "09:00",
        "bitis_saati": "17:00",
    }
    for did, ad, pol in _DOKTOR_HAM
]

POLIKLINIK_LISTESI = list(dict.fromkeys(d["poliklinik"] for d in DOKTORLAR))

POLIKLINIK_DOKTORLARI = {
    pol: [d for d in DOKTORLAR if d["poliklinik"] == pol]
    for pol in POLIKLINIK_LISTESI
}

SAAT_DILIMLERI = [
    ("Sabah", "09:00"),
    ("Sabah", "09:30"),
    ("Sabah", "10:30"),
    ("Sabah", "11:30"),
    ("Öğleden Sonra", "13:30"),
    ("Öğleden Sonra", "14:30"),
    ("Öğleden Sonra", "15:30"),
    ("Öğleden Sonra", "16:30"),
]
