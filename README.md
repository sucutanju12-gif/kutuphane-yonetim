# 📚 Kütüphane Yönetim Sistemi

Python, ilişkisel SQLite veritabanı (`FOREIGN KEY`, `INNER JOIN`), Pandas, Plotly ve Streamlit kullanılarak geliştirilmiş; kitap kataloğu, üye yönetimi, ödünç/iade iş kuralları ve gecikme cezası takibi sunan web uygulaması.

🔗 **Canlı Demo:** [Uygulamayı Tarayıcıda Aç](https://SENIN-KUTUPHANE-LINKIN.streamlit.app)

---

## ✨ Öne Çıkan Özellikler

* **İlişkisel Veritabanı Mimarisi:** `kitaplar`, `uyeler` ve `odunc_islemleri` tabloları arasında `PRAGMA foreign_keys = ON` ile zorunlu ilişkisel bütünlük ve `INNER JOIN` sorguları.
* **İş Kuralları ve Atomik İşlemler:** Müsait kopyası olmayan kitabın ödünç verilmesini ve aynı üyenin aynı kitabı ikinci kez almasını engelleyen kontroller; `commit/rollback` ile stok tutarlılığı.
* **Otomatik Gecikme Takibi ve Ceza Hesabı:** 14 günlük standart vade takibi, vadesi geçmiş aktif ödünçler için ana ekranda uyarı paneli ve iade sırasında günlük gecikme bedeli (5 TL/gün) hesabı.
* **Katalog & Üye Yönetimi:** ISBN/e-posta benzersizlik (`UNIQUE`) kontrolü, çoklu filtreleme/arama ve ödünç geçmişi olan kayıtların silinmesine karşı koruma.
* **Analitik Panel ve Raporlama:** Plotly ile tür bazlı ödünç dağılımı ve katalog doluluk grafikleri; ödünç geçmişini Excel uyumlu (`utf-8-sig`) CSV olarak dışa aktarma.
* **Tek Tıkla Demo Modu:** Gerçekçi kitap, üye, gecikmiş ve iade edilmiş örnek kayıtları tek butonla yükleme ve onaylı sıfırlama.

---

## 🛠️ Proje Mimarisi

| Dosya | Sorumluluk |
|---|---|
| `app.py` | Sekmeli Streamlit arayüzü, KPI kartları, gecikme paneli ve durum yönetimi (`st.session_state`) |
| `database.py` | 3 tablolu SQLite şeması, `FOREIGN KEY` kısıtları, `INNER JOIN` sorguları, ödünç/iade iş mantığı |
| `grafikler.py` | Plotly Express ile tür dağılımı ve katalog doluluk görselleştirmeleri |
| `.streamlit/config.toml` | Özel uygulama teması |

---

## 🚀 Yerel Ortamda Çalıştırma

```bash
git clone [https://github.com/KULLANICI_ADIN/kutuphane-yonetim.git](https://github.com/KULLANICI_ADIN/kutuphane-yonetim.git)
cd kutuphane-yonetim
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py

