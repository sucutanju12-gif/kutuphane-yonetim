import pandas as pd
import plotly.express as px


def tur_odunc_grafigi(odunc_df):
    """Ödünç alınan kitapların türlere göre dağılımını halka (donut) grafiği olarak döndürür."""
    if odunc_df.empty:
        return None

    tur_grup = (
        odunc_df.groupby("Tür", as_index=False)["İşlem ID"]
        .count()
        .rename(columns={"İşlem ID": "Ödünç Sayısı"})
        .sort_values(by="Ödünç Sayısı", ascending=False)
    )

    fig = px.pie(
        tur_grup,
        values="Ödünç Sayısı",
        names="Tür",
        title="Türlere Göre Ödünç Dağılımı",
        hole=0.45,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(margin=dict(t=45, b=20, l=20, r=20), showlegend=False)
    return fig


def katalog_doluluk_grafigi(kitap_df):
    """Tür bazında müsait ve ödünçte olan kopya sayılarını yığılmış sütun grafiğiyle gösterir."""
    if kitap_df.empty:
        return None

    gecici = kitap_df.copy()
    gecici["Ödünçte"] = gecici["Toplam Kopya"] - gecici["Müsait Kopya"]

    tur_ozet = gecici.groupby("Tür", as_index=False)[["Müsait Kopya", "Ödünçte"]].sum()
    uzun_df = tur_ozet.melt(
        id_vars="Tür",
        value_vars=["Müsait Kopya", "Ödünçte"],
        var_name="Durum",
        value_name="Kopya Sayısı",
    )

    fig = px.bar(
        uzun_df,
        x="Tür",
        y="Kopya Sayısı",
        color="Durum",
        barmode="stack",
        title="Tür Bazlı Katalog Doluluk Durumu",
        color_discrete_map={"Müsait Kopya": "#1F7A5C", "Ödünçte": "#E67E22"},
    )
    fig.update_layout(
        margin=dict(t=45, b=20, l=20, r=20),
        xaxis_title="Kitap Türü",
        yaxis_title="Kopya Sayısı",
    )
    return fig