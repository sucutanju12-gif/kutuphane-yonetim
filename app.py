from datetime import date
import pandas as pd
import streamlit as st
from database import (
    GUNLUK_CEZA_TL,
    init_db,
    kitap_ekle,
    kitaplari_getir,
    kitap_sil,
    uye_ekle,
    uyeleri_getir,
    uye_sil,
    kitap_odunc_ver,
    kitap_iade_al,
    odunc_islemlerini_getir,
    ornek_veri_yukle,
    tum_verileri_temizle,
)
from grafikler import tur_odunc_grafigi, katalog_doluluk_grafigi

st.set_page_config(page_title="Kütüphane Yönetim Sistemi", page_icon="📚", layout="wide")

init_db()

TURLER = [
    "Roman",
    "Klasik",
    "Distopya",
    "Bilim Kurgu",
    "Tarih / Bilim",
    "Yazılım",
    "Felsefe",
    "Diğer",
]


def bildirim_kaydet(basarili, mesaj):
    """st.rerun() sonrasında kullanıcıya gösterilecek işlem sonucunu saklar."""
    st.session_state["bildirim"] = (basarili, mesaj)


st.title("📚 Kütüphane Yönetim Sistemi")

# Rerun sonrası bekleyen bildirim varsa göster
if "bildirim" in st.session_state:
    durum, metin = st.session_state.pop("bildirim")
    if durum:
        st.success(metin)
    else:
        st.error(metin)

# --- VERİLERİ ÇEK ---
kitaplar = kitaplari_getir()
uyeler = uyeleri_getir()
oduncler = odunc_islemlerini_getir(sadece_aktif=False)

kitap_df = pd.DataFrame(
    kitaplar,
    columns=["ID", "ISBN", "Kitap Adı", "Yazar", "Tür", "Toplam Kopya", "Müsait Kopya"],
)
uye_df = pd.DataFrame(
    uyeler,
    columns=["ID", "Ad Soyad", "E-posta", "Telefon", "Kayıt Tarihi"],
)
odunc_df = pd.DataFrame(
    oduncler,
    columns=[
        "İşlem ID",
        "Kitap Adı",
        "Tür",
        "Üye",
        "Ödünç Tarihi",
        "Son Teslim",
        "İade Tarihi",
        "Ceza (TL)",
    ],
)

# --- SOL MENÜ (DEMO / SIFIRLAMA / BİLGİ) ---
st.sidebar.header("⚙️ Sistem ve Veri Yönetimi")
st.sidebar.caption(f"Standart ödünç süresi: **14 gün**  \nGünlük gecikme cezası: **{GUNLUK_CEZA_TL:.2f} TL**")

if st.sidebar.button("🧪 Örnek Veri Yükle (Demo)", use_container_width=True):
    ok, msg = ornek_veri_yukle()
    bildirim_kaydet(ok, msg)
    st.rerun()

sifirla_onay = st.sidebar.checkbox("Tüm verileri silmeyi onayla")
if st.sidebar.button("🗑️ Tüm Verileri Sıfırla", use_container_width=True, disabled=not sifirla_onay):
    tum_verileri_temizle()
    bildirim_kaydet(True, "Tüm kitap, üye ve ödünç kayıtları temizlendi.")
    st.rerun()

# --- BOŞ EKRAN KARŞILAMASI ---
if kitap_df.empty and uye_df.empty:
    st.info(
        "Kütüphane veritabanı şu an boş. Sekmelerden kendi kitap ve üyelerini ekleyebilir "
        "ya da sistemi hemen incelemek için tek tıkla örnek veri yükleyebilirsin."
    )
    if st.button("🧪 Tek Tıkla Örnek Veri Yükle (Demo)", type="primary"):
        ok, msg = ornek_veri_yukle()
        bildirim_kaydet(ok, msg)
        st.rerun()

# --- KPI ÖZET KARTLARI VE GECİKME HESABI ---
bugun = date.today()
aktif_df = odunc_df[odunc_df["İade Tarihi"].isna()].copy()

if not aktif_df.empty:
    son_teslim_tarihleri = pd.to_datetime(aktif_df["Son Teslim"]).dt.date
    aktif_df["Gecikme (Gün)"] = [max((bugun - t).days, 0) for t in son_teslim_tarihleri]
    aktif_df["Güncel Ceza (TL)"] = aktif_df["Gecikme (Gün)"] * GUNLUK_CEZA_TL
    gecikmis_df = aktif_df[aktif_df["Gecikme (Gün)"] > 0]
else:
    gecikmis_df = pd.DataFrame()

toplam_kopya = int(kitap_df["Toplam Kopya"].sum()) if not kitap_df.empty else 0
musait_kopya = int(kitap_df["Müsait Kopya"].sum()) if not kitap_df.empty else 0

k1, k2, k3, k4 = st.columns(4)
k1.metric("Katalog (Kitap / Kopya)", f"{len(kitap_df)} / {toplam_kopya}")
k2.metric("Müsait Kopya", f"{musait_kopya}")
k3.metric("Kayıtlı Üye", f"{len(uye_df)}")
k4.metric("Aktif / Gecikmiş Ödünç", f"{len(aktif_df)} / {len(gecikmis_df)}")

# --- GECİKME UYARI PANELİ ---
if not gecikmis_df.empty:
    st.error(f"🚨 Vadesi geçmiş **{len(gecikmis_df)}** adet aktif ödünç işlemi bulunuyor!")
    with st.expander("⚠️ Gecikmiş Kitapları Görüntüle", expanded=True):
        st.dataframe(
            gecikmis_df[
                ["İşlem ID", "Kitap Adı", "Üye", "Son Teslim", "Gecikme (Gün)", "Güncel Ceza (TL)"]
            ],
            use_container_width=True,
            hide_index=True,
            column_config={
                "Güncel Ceza (TL)": st.column_config.NumberColumn("Güncel Ceza", format="%.2f TL")
            },
        )

st.divider()

# --- SEKMELİ YÖNETİM PANELİ ---
tab_odunc, tab_kitap, tab_uye, tab_analiz = st.tabs(
    ["🔄 Ödünç & İade", "📖 Kitap Kataloğu", "👥 Üyeler", "📊 Analiz ve Grafikler"]
)

# ==================== 1. ÖDÜNÇ & İADE ====================
with tab_odunc:
    col_ver, col_al = st.columns(2)

    with col_ver:
        st.subheader("📤 Kitap Ödünç Ver")
        musait_kitaplar = kitap_df[kitap_df["Müsait Kopya"] > 0]

        if not musait_kitaplar.empty and not uye_df.empty:
            with st.form("odunc_ver_formu"):
                kitap_secenek = {
                    row["ID"]: f"{row['Kitap Adı']} — {row['Yazar']} (Müsait: {row['Müsait Kopya']})"
                    for _, row in musait_kitaplar.iterrows()
                }
                uye_secenek = {
                    row["ID"]: f"{row['Ad Soyad']} ({row['E-posta']})"
                    for _, row in uye_df.iterrows()
                }

                secili_kitap_id = st.selectbox(
                    "Kitap Seç",
                    options=list(kitap_secenek.keys()),
                    format_func=lambda x: kitap_secenek[x],
                )
                secili_uye_id = st.selectbox(
                    "Üye Seç",
                    options=list(uye_secenek.keys()),
                    format_func=lambda x: uye_secenek[x],
                )
                vade = st.number_input("Ödünç Süresi (Gün)", min_value=1, max_value=60, value=14)

                if st.form_submit_button("Ödünç Ver", type="primary", use_container_width=True):
                    ok, msg = kitap_odunc_ver(int(secili_kitap_id), int(secili_uye_id), int(vade))
                    bildirim_kaydet(ok, msg)
                    st.rerun()
        else:
            st.info("Ödünç verebilmek için en az bir müsait kitap ve bir kayıtlı üye bulunmalıdır.")

    with col_al:
        st.subheader("📥 Kitap İade Al")
        if not aktif_df.empty:
            with st.form("iade_al_formu"):
                aktif_secenek = {
                    row["İşlem ID"]: (
                        f"#{row['İşlem ID']} | {row['Kitap Adı']} → {row['Üye']} "
                        f"(Son Teslim: {row['Son Teslim']})"
                    )
                    for _, row in aktif_df.iterrows()
                }
                secili_odunc_id = st.selectbox(
                    "İade Edilecek İşlem",
                    options=list(aktif_secenek.keys()),
                    format_func=lambda x: aktif_secenek[x],
                )
                if st.form_submit_button("İadeyi Onayla", type="primary", use_container_width=True):
                    ok, msg = kitap_iade_al(int(secili_odunc_id))
                    bildirim_kaydet(ok, msg)
                    st.rerun()
        else:
            st.info("Şu an iade bekleyen aktif bir ödünç işlemi yok.")

    st.divider()
    st.subheader("📋 Ödünç İşlem Geçmişi")
    durum_filtresi = st.radio(
        "Gösterim",
        ["Tümü", "Sadece Aktif", "Sadece İade Edilenler"],
        horizontal=True,
    )

    if not odunc_df.empty:
        if durum_filtresi == "Sadece Aktif":
            goster_df = odunc_df[odunc_df["İade Tarihi"].isna()]
        elif durum_filtresi == "Sadece İade Edilenler":
            goster_df = odunc_df[odunc_df["İade Tarihi"].notna()]
        else:
            goster_df = odunc_df

        st.dataframe(
            goster_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "İşlem ID": st.column_config.NumberColumn("ID", format="#%d", width="small"),
                "Ceza (TL)": st.column_config.NumberColumn("Ceza", format="%.2f TL"),
            },
        )

        csv_verisi = goster_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="📥 Ödünç Geçmişini CSV Olarak İndir",
            data=csv_verisi,
            file_name=f"kutuphane_odunc_raporu_{date.today()}.csv",
            mime="text/csv",
        )
    else:
        st.info("Henüz kaydedilmiş bir ödünç işlemi bulunmuyor.")

# ==================== 2. KİTAP KATALOĞU ====================
with tab_kitap:
    with st.expander("➕ Yeni Kitap Ekle", expanded=False):
        with st.form("kitap_ekle_formu", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                isbn = st.text_input("ISBN", placeholder="Örn: 978-9750718533")
                baslik = st.text_input("Kitap Adı", placeholder="Örn: 1984")
                yazar = st.text_input("Yazar", placeholder="Örn: George Orwell")
            with c2:
                tur = st.selectbox("Tür", TURLER)
                kopya = st.number_input("Toplam Kopya Sayısı", min_value=1, max_value=100, value=1)

            if st.form_submit_button("Kitabı Kaydet", type="primary"):
                if not isbn.strip() or not baslik.strip() or not yazar.strip():
                    st.error("ISBN, Kitap Adı ve Yazar alanları zorunludur.")
                else:
                    ok, msg = kitap_ekle(isbn, baslik, yazar, tur, int(kopya))
                    bildirim_kaydet(ok, msg)
                    st.rerun()

    if not kitap_df.empty:
        f1, f2, f3 = st.columns([2, 1, 1])
        kitap_ara = f1.text_input("Kitap, Yazar veya ISBN Ara", placeholder="Aramak için yaz...")
        tur_filtre = f2.multiselect("Tür Filtrele", options=TURLER, placeholder="Tümü")
        sadece_musait = f3.checkbox("Sadece müsait olanlar")

        k_maske = pd.Series(True, index=kitap_df.index)
        if kitap_ara.strip():
            aranan = kitap_ara.strip()
            k_maske &= (
                kitap_df["Kitap Adı"].str.contains(aranan, case=False, regex=False)
                | kitap_df["Yazar"].str.contains(aranan, case=False, regex=False)
                | kitap_df["ISBN"].str.contains(aranan, case=False, regex=False)
            )
        if tur_filtre:
            k_maske &= kitap_df["Tür"].isin(tur_filtre)
        if sadece_musait:
            k_maske &= kitap_df["Müsait Kopya"] > 0

        st.dataframe(kitap_df[k_maske], use_container_width=True, hide_index=True)

        with st.expander("🗑️ Kitap Sil"):
            sil_kitap_secenek = {
                row["ID"]: f"#{row['ID']} | {row['Kitap Adı']} ({row['Yazar']})"
                for _, row in kitap_df.iterrows()
            }
            silinecek_kitap_id = st.selectbox(
                "Silinecek Kitabı Seç",
                options=list(sil_kitap_secenek.keys()),
                format_func=lambda x: sil_kitap_secenek[x],
            )
            if st.button("Seçili Kitabı Sil", type="primary"):
                ok, msg = kitap_sil(int(silinecek_kitap_id))
                bildirim_kaydet(ok, msg)
                st.rerun()
    else:
        st.info("Katalogda henüz kitap bulunmuyor.")

# ==================== 3. ÜYELER ====================
with tab_uye:
    with st.expander("➕ Yeni Üye Kaydet", expanded=False):
        with st.form("uye_ekle_formu", clear_on_submit=True):
            u1, u2 = st.columns(2)
            with u1:
                ad_soyad = st.text_input("Ad Soyad", placeholder="Örn: Ali Veli")
                eposta = st.text_input("E-posta", placeholder="Örn: ali.veli@ornek.com")
            with u2:
                telefon = st.text_input("Telefon (İsteğe bağlı)", placeholder="05XX XXX XX XX")

            if st.form_submit_button("Üyeyi Kaydet", type="primary"):
                if not ad_soyad.strip() or not eposta.strip():
                    st.error("Ad Soyad ve E-posta alanları zorunludur.")
                else:
                    ok, msg = uye_ekle(ad_soyad, eposta, telefon)
                    bildirim_kaydet(ok, msg)
                    st.rerun()

    if not uye_df.empty:
        uye_ara = st.text_input("Üye Adı veya E-posta Ara", placeholder="Aramak için yaz...")
        if uye_ara.strip():
            aranan = uye_ara.strip()
            u_maske = uye_df["Ad Soyad"].str.contains(aranan, case=False, regex=False) | uye_df[
                "E-posta"
            ].str.contains(aranan, case=False, regex=False)
            st.dataframe(uye_df[u_maske], use_container_width=True, hide_index=True)
        else:
            st.dataframe(uye_df, use_container_width=True, hide_index=True)

        with st.expander("🗑️ Üye Sil"):
            sil_uye_secenek = {
                row["ID"]: f"#{row['ID']} | {row['Ad Soyad']} ({row['E-posta']})"
                for _, row in uye_df.iterrows()
            }
            silinecek_uye_id = st.selectbox(
                "Silinecek Üyeyi Seç",
                options=list(sil_uye_secenek.keys()),
                format_func=lambda x: sil_uye_secenek[x],
            )
            if st.button("Seçili Üyeyi Sil", type="primary"):
                ok, msg = uye_sil(int(silinecek_uye_id))
                bildirim_kaydet(ok, msg)
                st.rerun()
    else:
        st.info("Kayıtlı üye bulunmuyor.")

# ==================== 4. ANALİZ VE GRAFİKLER ====================
with tab_analiz:
    g1, g2 = st.columns(2)
    with g1:
        fig_tur = tur_odunc_grafigi(odunc_df)
        if fig_tur is not None:
            st.plotly_chart(fig_tur, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Grafik için en az bir ödünç işlemi gereklidir.")

    with g2:
        fig_doluluk = katalog_doluluk_grafigi(kitap_df)
        if fig_doluluk is not None:
            st.plotly_chart(fig_doluluk, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Grafik için katalogda en az bir kitap bulunmalıdır.")