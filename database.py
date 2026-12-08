from datetime import date, datetime, timedelta
import sqlite3

DB_NAME = "kutuphane.db"
GUNLUK_CEZA_TL = 5.0


def get_connection():
    """SQLite bağlantısı açar ve yabancı anahtar (FOREIGN KEY) denetimini etkinleştirir."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Kitaplar, üyeler ve ödünç işlemleri tablolarını ilişkisel olarak oluşturur."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kitaplar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            isbn TEXT UNIQUE NOT NULL,
            baslik TEXT NOT NULL,
            yazar TEXT NOT NULL,
            tur TEXT NOT NULL,
            toplam_kopya INTEGER NOT NULL CHECK(toplam_kopya >= 1),
            musait_kopya INTEGER NOT NULL CHECK(musait_kopya >= 0)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS uyeler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ad_soyad TEXT NOT NULL,
            eposta TEXT UNIQUE NOT NULL,
            telefon TEXT,
            kayit_tarihi TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS odunc_islemleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kitap_id INTEGER NOT NULL,
            uye_id INTEGER NOT NULL,
            odunc_tarihi TEXT NOT NULL,
            son_teslim_tarihi TEXT NOT NULL,
            iade_tarihi TEXT,
            gecikme_cezasi REAL DEFAULT 0.0,
            FOREIGN KEY (kitap_id) REFERENCES kitaplar(id),
            FOREIGN KEY (uye_id) REFERENCES uyeler(id)
        )
    """)

    conn.commit()
    conn.close()


# --- KİTAP İŞLEMLERİ ---
def kitap_ekle(isbn, baslik, yazar, tur, toplam_kopya):
    """Yeni kitap ekler. Aynı ISBN varsa hata mesajı döndürür."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO kitaplar (isbn, baslik, yazar, tur, toplam_kopya, musait_kopya)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (isbn.strip(), baslik.strip(), yazar.strip(), tur, toplam_kopya, toplam_kopya),
        )
        conn.commit()
        return True, f"'{baslik}' kataloğa eklendi."
    except sqlite3.IntegrityError:
        return False, "Bu ISBN numarasına sahip bir kitap zaten kayıtlı."
    finally:
        conn.close()


def kitaplari_getir():
    """Tüm kitapları başlığa göre alfabetik listeler."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, isbn, baslik, yazar, tur, toplam_kopya, musait_kopya
        FROM kitaplar
        ORDER BY baslik ASC
    """)
    veriler = cursor.fetchall()
    conn.close()
    return veriler


def kitap_sil(kitap_id):
    """Ödünç geçmişi olmayan kitabı siler; geçmişi varsa ilişkisel bütünlük gereği engeller."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM kitaplar WHERE id = ?", (kitap_id,))
        conn.commit()
        return True, "Kitap katalogdan silindi."
    except sqlite3.IntegrityError:
        return False, "Bu kitabın ödünç işlem geçmişi bulunduğu için silinemez."
    finally:
        conn.close()


# --- ÜYE İŞLEMLERİ ---
def uye_ekle(ad_soyad, eposta, telefon):
    """Yeni üye kaydeder. Aynı e-posta varsa hata mesajı döndürür."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO uyeler (ad_soyad, eposta, telefon, kayit_tarihi)
            VALUES (?, ?, ?, ?)
            """,
            (ad_soyad.strip(), eposta.strip().lower(), telefon.strip(), str(date.today())),
        )
        conn.commit()
        return True, f"'{ad_soyad}' üye olarak kaydedildi."
    except sqlite3.IntegrityError:
        return False, "Bu e-posta adresiyle kayıtlı bir üye zaten mevcut."
    finally:
        conn.close()


def uyeleri_getir():
    """Tüm üyeleri en yeni kayıttan eskiye doğru listeler."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, ad_soyad, eposta, telefon, kayit_tarihi
        FROM uyeler
        ORDER BY id DESC
    """)
    veriler = cursor.fetchall()
    conn.close()
    return veriler


def uye_sil(uye_id):
    """Ödünç geçmişi olmayan üyeyi siler."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM uyeler WHERE id = ?", (uye_id,))
        conn.commit()
        return True, "Üye kaydı silindi."
    except sqlite3.IntegrityError:
        return False, "Bu üyenin ödünç işlem geçmişi bulunduğu için silinemez."
    finally:
        conn.close()


# --- ÖDÜNÇ VERME VE İADE İŞ KURALLARI ---
def kitap_odunc_ver(kitap_id, uye_id, vade_gun=14):
    """Müsait kopya ve çifte ödünç kontrolü yaparak kitabı üyeye ödünç verir."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT baslik, musait_kopya FROM kitaplar WHERE id = ?", (kitap_id,))
        kitap = cursor.fetchone()
        if not kitap or kitap[1] <= 0:
            return False, "Bu kitabın şu an müsait kopyası bulunmuyor."

        cursor.execute(
            """
            SELECT id FROM odunc_islemleri
            WHERE kitap_id = ? AND uye_id = ? AND iade_tarihi IS NULL
            """,
            (kitap_id, uye_id),
        )
        if cursor.fetchone():
            return False, "Bu üye aynı kitabı zaten ödünç almış ve henüz iade etmemiş."

        bugun = date.today()
        son_teslim = bugun + timedelta(days=vade_gun)

        cursor.execute(
            """
            INSERT INTO odunc_islemleri (kitap_id, uye_id, odunc_tarihi, son_teslim_tarihi)
            VALUES (?, ?, ?, ?)
            """,
            (kitap_id, uye_id, str(bugun), str(son_teslim)),
        )
        cursor.execute(
            "UPDATE kitaplar SET musait_kopya = musait_kopya - 1 WHERE id = ?",
            (kitap_id,),
        )
        conn.commit()
        return True, f"'{kitap[0]}' ödünç verildi. Son teslim tarihi: {son_teslim}"
    except Exception as e:
        conn.rollback()
        return False, f"İşlem sırasında hata oluştu: {e}"
    finally:
        conn.close()


def kitap_iade_al(odunc_id, gunluk_ceza=GUNLUK_CEZA_TL):
    """Kitabı iade alır, gecikme varsa günlük ceza hesaplar ve müsait kopyayı artırır."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT kitap_id, son_teslim_tarihi, iade_tarihi
            FROM odunc_islemleri
            WHERE id = ?
            """,
            (odunc_id,),
        )
        kayit = cursor.fetchone()
        if not kayit:
            return False, "Ödünç kaydı bulunamadı."
        if kayit[2] is not None:
            return False, "Bu işlem zaten iade edilmiş."

        kitap_id = kayit[0]
        son_teslim = datetime.strptime(kayit[1], "%Y-%m-%d").date()
        bugun = date.today()

        gecikme_gun = max((bugun - son_teslim).days, 0)
        ceza = gecikme_gun * gunluk_ceza

        cursor.execute(
            """
            UPDATE odunc_islemleri
            SET iade_tarihi = ?, gecikme_cezasi = ?
            WHERE id = ?
            """,
            (str(bugun), ceza, odunc_id),
        )
        cursor.execute(
            "UPDATE kitaplar SET musait_kopya = musait_kopya + 1 WHERE id = ?",
            (kitap_id,),
        )
        conn.commit()

        if gecikme_gun > 0:
            return True, f"İade alındı. {gecikme_gun} gün gecikme nedeniyle ceza: {ceza:.2f} TL"
        return True, "Kitap zamanında iade alındı. Gecikme cezası yok."
    except Exception as e:
        conn.rollback()
        return False, f"İade sırasında hata oluştu: {e}"
    finally:
        conn.close()


def odunc_islemlerini_getir(sadece_aktif=False):
    """Üç tabloyu JOIN ile birleştirerek ödünç işlemlerini okunabilir şekilde döndürür."""
    conn = get_connection()
    cursor = conn.cursor()

    kosul = "WHERE o.iade_tarihi IS NULL" if sadece_aktif else ""
    cursor.execute(f"""
        SELECT
            o.id,
            k.baslik,
            k.tur,
            u.ad_soyad,
            o.odunc_tarihi,
            o.son_teslim_tarihi,
            o.iade_tarihi,
            o.gecikme_cezasi
        FROM odunc_islemleri o
        INNER JOIN kitaplar k ON o.kitap_id = k.id
        INNER JOIN uyeler u ON o.uye_id = u.id
        {kosul}
        ORDER BY o.id DESC
    """)
    veriler = cursor.fetchall()
    conn.close()
    return veriler


# --- DEMO VERİSİ VE SIFIRLAMA ---
def ornek_veri_yukle():
    """Test ve canlı demo için örnek kitaplar, üyeler ve ödünç/gecikme kayıtları ekler."""
    if kitaplari_getir() or uyeleri_getir():
        return False, "Örnek veri yüklemek için önce mevcut verileri sıfırlamalısın."

    ornek_kitaplar = [
        ("978-9750718533", "1984", "George Orwell", "Distopya", 3, 2),
        ("978-9750719387", "Hayvan Çiftliği", "George Orwell", "Distopya", 2, 1),
        ("978-9754589023", "Suç ve Ceza", "Fyodor Dostoyevski", "Klasik", 4, 3),
        ("978-6053606604", "Sapiens", "Yuval Noah Harari", "Tarih / Bilim", 3, 2),
        ("978-9750738609", "Kürk Mantolu Madonna", "Sabahattin Ali", "Roman", 2, 2),
        ("978-6052980811", "Clean Code", "Robert C. Martin", "Yazılım", 2, 1),
        ("978-6053757818", "Dune", "Frank Herbert", "Bilim Kurgu", 3, 3),
    ]

    bugun = date.today()
    ornek_uyeler = [
        ("Ayşe Yılmaz", "ayse.yilmaz@ornek.com", "0532 111 22 33", str(bugun - timedelta(days=45))),
        ("Mehmet Demir", "mehmet.demir@ornek.com", "0533 222 33 44", str(bugun - timedelta(days=30))),
        ("Zeynep Kaya", "zeynep.kaya@ornek.com", "0534 333 44 55", str(bugun - timedelta(days=20))),
        ("Can Öztürk", "can.ozturk@ornek.com", "0535 444 55 66", str(bugun - timedelta(days=10))),
    ]

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.executemany(
            """
            INSERT INTO kitaplar (isbn, baslik, yazar, tur, toplam_kopya, musait_kopya)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ornek_kitaplar,
        )
        cursor.executemany(
            """
            INSERT INTO uyeler (ad_soyad, eposta, telefon, kayit_tarihi)
            VALUES (?, ?, ?, ?)
            """,
            ornek_uyeler,
        )

        # Aktif (gecikmiş), aktif (süresi içinde) ve iade edilmiş karma kayıtlar
        ornek_oduncler = [
            # 1: Gecikmiş aktif ödünç (5 gün gecikmiş)
            (1, 1, str(bugun - timedelta(days=19)), str(bugun - timedelta(days=5)), None, 0.0),
            # 2: Gecikmiş aktif ödünç (2 gün gecikmiş)
            (6, 2, str(bugun - timedelta(days=16)), str(bugun - timedelta(days=2)), None, 0.0),
            # 3: Süresi içinde aktif ödünç
            (2, 3, str(bugun - timedelta(days=4)), str(bugun + timedelta(days=10)), None, 0.0),
            # 4: Süresi içinde aktif ödünç
            (3, 4, str(bugun - timedelta(days=2)), str(bugun + timedelta(days=12)), None, 0.0),
            # 5: Süresi içinde aktif ödünç
            (4, 1, str(bugun - timedelta(days=1)), str(bugun + timedelta(days=13)), None, 0.0),
            # 6: Zamanında iade edilmiş
            (5, 2, str(bugun - timedelta(days=25)), str(bugun - timedelta(days=11)), str(bugun - timedelta(days=13)), 0.0),
            # 7: 3 gün gecikmeli iade edilmiş (15 TL ceza)
            (7, 3, str(bugun - timedelta(days=22)), str(bugun - timedelta(days=8)), str(bugun - timedelta(days=5)), 15.0),
        ]

        cursor.executemany(
            """
            INSERT INTO odunc_islemleri (kitap_id, uye_id, odunc_tarihi, son_teslim_tarihi, iade_tarihi, gecikme_cezasi)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ornek_oduncler,
        )
        conn.commit()
        return True, "Örnek kitaplar, üyeler ve ödünç kayıtları yüklendi."
    finally:
        conn.close()


def tum_verileri_temizle():
    """Foreign key sırasına uygun olarak tüm tabloları ve ID sayaçlarını temizler."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM odunc_islemleri")
    cursor.execute("DELETE FROM kitaplar")
    cursor.execute("DELETE FROM uyeler")
    cursor.execute(
        "DELETE FROM sqlite_sequence WHERE name IN ('odunc_islemleri', 'kitaplar', 'uyeler')"
    )
    conn.commit()
    conn.close()