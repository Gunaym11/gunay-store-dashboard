import streamlit as st
import pandas as pd
import plotly.express as px

# =========================================================
# 1. SƏHİFƏ VƏ MAĞAZA DİZAYNI
# =========================================================
st.set_page_config(
    page_title="DİV Store | Sales Analytics",
    page_icon="🛍️",
    layout="wide"
)

st.markdown("""
<style>
    .stApp { background: #f4f6fb; }
    [data-testid="stSidebar"] {
        background: #12213a;
    }
    [data-testid="stSidebar"] * { color: #ffffff; }
    .store-title {
        font-size: 34px;
        font-weight: 800;
        color: #172b4d;
        margin-bottom: 2px;
    }
    .store-subtitle {
        color: #718096;
        font-size: 15px;
        margin-bottom: 22px;
    }
    [data-testid="stMetric"] {
        background: #ffffff;
        padding: 18px;
        border: 1px solid #e7ecf4;
        border-radius: 15px;
        box-shadow: 0 3px 12px rgba(20, 40, 80, .05);
    }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 14px;
    }
    .section-note {
        color: #718096;
        font-size: 13px;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="store-title">🛍️ DİV Store</div>
<div class="store-subtitle">
    Onlayn mağaza · Məhsullar · Sifarişlər · Satış analitikası
</div>
""", unsafe_allow_html=True)

# =========================================================
# 2. DATASETİN YÜKLƏNMƏSİ
# =========================================================
@st.cache_data
def load_data():
    return pd.read_csv("data/orders_dirty.csv")

try:
    raw_df = load_data()
except FileNotFoundError:
    st.error("Dataset tapılmadı. orders_dirty.csv faylını project.py faylının yanındakı data qovluğuna yerləşdir.")
    st.stop()

required_columns = [
    "order_id", "order_date", "customer_age", "city",
    "category", "payment_method", "unit_price",
    "quantity", "delivery_days", "rating"
]
missing_columns = [c for c in required_columns if c not in raw_df.columns]
if missing_columns:
    st.error(f"Datasetdə çatışmayan sütunlar: {missing_columns}")
    st.stop()

# =========================================================
# 3. DATA QUALITY AUDIT - TƏMİZLƏMƏDƏN ƏVVƏL
# =========================================================
st.subheader("📋 Mağaza məlumatlarına ümumi baxış")

a, b, c = st.columns(3)
a.metric("Dataset sətirləri", f"{len(raw_df):,}")
b.metric("Sütun sayı", len(raw_df.columns))
baku_rows = raw_df["city"].astype("string").str.strip().str.casefold().eq("baku").sum()
c.metric("Bakı üzrə ilkin sətirlər", f"{baku_rows:,}")

with st.expander("1. Data Quality Audit – məlumat keyfiyyətinin yoxlanılması"):
    st.markdown("**Hər sütun üzrə boş dəyərlər**")
    missing_report = raw_df.isna().sum().rename("Boş dəyərlər").to_frame()
    missing_report["Boş dəyər faizi (%)"] = (
        raw_df.isna().mean().mul(100).round(2)
    )
    st.dataframe(missing_report, use_container_width=True)

    st.markdown("**Dublikatlar**")
    d1, d2 = st.columns(2)
    d1.metric("Tam təkrarlanan sətirlər", int(raw_df.duplicated().sum()))
    d2.metric("Təkrarlanan order_id sayı", int(raw_df["order_id"].duplicated().sum()))

    st.markdown("**Mövcud data tipləri**")
    types_report = pd.DataFrame({
        "Sütun": raw_df.columns,
        "Mövcud tip": raw_df.dtypes.astype(str).values
    })
    st.dataframe(types_report, use_container_width=True)

    st.markdown("**Rəqəm sütunlarında çevrilə bilməyən dəyərlər**")
    audit_numeric = raw_df.copy()
    for col in ["customer_age", "unit_price", "quantity", "delivery_days", "rating"]:
        converted = pd.to_numeric(
            audit_numeric[col].astype(str).str.replace(",", ".", regex=False),
            errors="coerce"
        )
        invalid_type_count = (audit_numeric[col].notna() & converted.isna()).sum()
        st.write(f"**{col}** — rəqəmə çevrilə bilməyən: {int(invalid_type_count)}")

    st.markdown("**Məntiqsiz dəyərlər**")
    audit_num = raw_df.copy()
    for col in ["customer_age", "unit_price", "quantity", "delivery_days", "rating"]:
        audit_num[col] = pd.to_numeric(
            audit_num[col].astype(str).str.replace(",", ".", regex=False),
            errors="coerce"
        )

    invalid_checks = {
        "Yaş (<18 və ya >100)": (
            (audit_num["customer_age"] < 18) | (audit_num["customer_age"] > 100)
        ).sum(),
        "Qiymət (≤0)": (audit_num["unit_price"] <= 0).sum(),
        "Miqdar (≤0)": (audit_num["quantity"] <= 0).sum(),
        "Çatdırılma günü (<0)": (audit_num["delivery_days"] < 0).sum(),
        "Reytinq (<1 və ya >5)": (
            (audit_num["rating"] < 1) | (audit_num["rating"] > 5)
        ).sum()
    }
    st.dataframe(
        pd.DataFrame.from_dict(invalid_checks, orient="index", columns=["Yanlış dəyər sayı"]),
        use_container_width=True
    )

    st.markdown("**Təmizləmə qərarları və əsaslandırma**")
    st.markdown("""
    - Tam eyni sətirlər silinir, çünki eyni qeydin təkrar sayılmasının qarşısı alınmalıdır.
    - Rəqəmə çevrilə bilməyən dəyərlər boş dəyərə çevrilir; səhv mətni rəqəm kimi istifadə etmək olmaz.
    - 18-dən aşağı və 100-dən yuxarı yaşlar, sıfır/mənfi qiymət və miqdar, 1–5 xaricində reytinq məntiqsiz qəbul edilir və boş edilir.
    - Mənfi çatdırılma müddəti etibarsızdır. 0 gün isə mümkün ola bildiyindən saxlanılır.
    - Digər boş dəyərlər avtomatik doldurulmur: orta/medianla doldurma yalnız ayrıca əsaslandırıldıqda edilməlidir.
    """)

# =========================================================
# 4. STANDARTLAŞDIRMA VƏ DATA CLEANING
# =========================================================
df = raw_df.copy()

# Mətn və rəqəm formatları
for col in ["customer_age", "unit_price", "quantity", "delivery_days", "rating"]:
    df[col] = pd.to_numeric(
        df[col].astype(str).str.replace(",", ".", regex=False),
        errors="coerce"
    )

# Tarix formatı
df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce", dayfirst=True)

# Şəhər, kateqoriya və ödəniş adları
for col in ["city", "category", "payment_method"]:
    df[col] = (
        df[col].astype("string")
        .str.strip()
        .str.replace("_", " ", regex=False)
        .str.replace(r"\s+", " ", regex=True)
        .str.title()
    )

# Dublikat sətirlər
df = df.drop_duplicates().copy()

# Məntiqsiz dəyərlər
df.loc[(df["customer_age"] < 18) | (df["customer_age"] > 100), "customer_age"] = pd.NA
df.loc[df["unit_price"] <= 0, "unit_price"] = pd.NA
df.loc[df["quantity"] <= 0, "quantity"] = pd.NA
df.loc[df["delivery_days"] < 0, "delivery_days"] = pd.NA
df.loc[(df["rating"] < 1) | (df["rating"] > 5), "rating"] = pd.NA

# Şəhər adında Bakı yazılışını vahidləşdir
df["city"] = df["city"].replace({
    "Baki": "Baku",
    "Baku City": "Baku"
})

# Ödəniş üsullarında tez-tez rast gəlinən yazılış fərqlərini vahidləşdir
payment_map = {
    "Cash": "Cash On Delivery",
    "Cash On Delivery": "Cash On Delivery",
    "Credit Card": "Card",
    "Debit Card": "Card",
    "Card": "Card",
    "E Wallet": "Wallet",
    "Ewallet": "Wallet",
    "Wallet": "Wallet",
    "Bank Transfer": "Online Transfer",
    "Online Transfer": "Online Transfer"
}
df["payment_method"] = df["payment_method"].replace(payment_map)

# Təmizlənmiş datanı ayrıca faylda saxla
df.to_csv("data/orders_cleaned.csv", index=False, encoding="utf-8-sig")

with st.expander("2. Standartlaşdırma və təmizləmə nəticələri"):
    st.success("Təmizlənmiş məlumat data/orders_cleaned.csv faylında saxlanıldı.")
    x, y = st.columns(2)
    x.metric("Təmizləmədən sonrakı sətir sayı", f"{len(df):,}")
    y.metric("Qalan dublikat", int(df.duplicated().sum()))
    st.markdown("**Standartlaşdırılmış sütunlar**")
    st.dataframe(
        df[["order_date", "city", "category", "payment_method", "unit_price"]].head(15),
        use_container_width=True
    )
    st.markdown("**Təmizləmədən sonra boş dəyərlər**")
    st.dataframe(df.isna().sum().rename("Boş dəyərlər"), use_container_width=True)

# =========================================================
# 5. GƏLİR SÜTUNU VƏ ƏSAS DATA
# =========================================================
df["revenue"] = df["quantity"] * df["unit_price"]
df["month"] = df["order_date"].dt.to_period("M").astype("string")

# Satış hesablamalarında zəruri sütunları dolu olan sətirlər
sales = df.dropna(subset=[
    "order_id", "order_date", "unit_price", "quantity", "revenue"
]).copy()

if sales.empty:
    st.warning("Təhlil üçün etibarlı satış məlumatı qalmayıb. Dataseti yoxla.")
    st.stop()

# Sifariş səviyyəsində cəmləmə: bir sifarişdə bir neçə məhsul ola bilər
orders = sales.groupby("order_id", as_index=False).agg(
    order_date=("order_date", "min"),
    city=("city", "first"),
    customer_age=("customer_age", "first"),
    payment_method=("payment_method", "first"),
    order_revenue=("revenue", "sum"),
    delivery_days=("delivery_days", "mean"),
    rating=("rating", "mean")
)
orders["month"] = orders["order_date"].dt.to_period("M").astype("string")

# =========================================================
# 6. SOL MENYU – MAĞAZA NAVİQASİYASI VƏ FİLTRLƏR
# =========================================================
st.sidebar.markdown("# 🛍️ DİV Store")
st.sidebar.caption("Mağaza analitika paneli")
st.sidebar.markdown("---")
st.sidebar.markdown("### Kateqoriyalar")

category_list = sorted(sales["category"].dropna().unique().tolist())
selected_category = st.sidebar.radio(
    "Kateqoriya seç",
    ["Bütün kateqoriyalar"] + category_list,
    label_visibility="collapsed"
)

st.sidebar.markdown("---")
st.sidebar.markdown("### 🏙️ Şəhər")
city_list = sorted(sales["city"].dropna().unique().tolist())
selected_city = st.sidebar.selectbox("Şəhər seç", ["Bütün şəhərlər"] + city_list)

st.sidebar.markdown("### 💳 Ödəniş üsulu")
payment_list = sorted(sales["payment_method"].dropna().unique().tolist())
selected_payments = st.sidebar.multiselect(
    "Ödəniş üsulunu seç",
    payment_list,
    default=payment_list
)

st.sidebar.markdown("---")
st.sidebar.caption("DİV Store · Sales Analytics")

# Filtrləri satış cədvəlinə tətbiq et
filtered = sales.copy()
if selected_category != "Bütün kateqoriyalar":
    filtered = filtered[filtered["category"] == selected_category]
if selected_city != "Bütün şəhərlər":
    filtered = filtered[filtered["city"] == selected_city]
filtered = filtered[filtered["payment_method"].isin(selected_payments)]

# Tarix filtri
if not filtered.empty:
    min_date = filtered["order_date"].min().date()
    max_date = filtered["order_date"].max().date()
    date_selection = st.sidebar.date_input(
        "📅 Tarix aralığı",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date
    )
    if isinstance(date_selection, (tuple, list)) and len(date_selection) == 2:
        start_date, end_date = date_selection
        filtered = filtered[
            filtered["order_date"].dt.date.between(start_date, end_date)
        ]

if filtered.empty:
    st.warning("Seçilmiş filtrlərə uyğun məlumat tapılmadı. Sol menyudakı filtrləri dəyiş.")
    st.stop()

# Sifariş səviyyəsində filtrlənmiş məlumat
filtered_order_ids = filtered["order_id"].dropna().unique()
filtered_orders = orders[orders["order_id"].isin(filtered_order_ids)].copy()

# =========================================================
# 7. MAĞAZA ANA SƏHİFƏSİ VƏ KPI-LAR
# =========================================================
st.markdown("## 🏬 Mağazanın ümumi göstəriciləri")

total_revenue = filtered["revenue"].sum()
order_count = filtered["order_id"].nunique()
average_order_value = (
    filtered_orders["order_revenue"].mean()
    if not filtered_orders.empty else 0
)
units_sold = filtered["quantity"].sum()

k1, k2, k3, k4 = st.columns(4)
k1.metric("💰 Ümumi gəlir", f"{total_revenue:,.2f} AZN")
k2.metric("📦 Sifariş sayı", f"{order_count:,}")
k3.metric("🛒 Orta sifariş dəyəri", f"{average_order_value:,.2f} AZN")
k4.metric("🧺 Satılan məhsul sayı", f"{units_sold:,.0f}")

st.markdown("---")

# Mağaza vitrini - kateqoriya üzrə məhsul/satış xülasəsi
st.markdown("## 🛍️ Mağaza vitrini")
category_summary = (
    filtered.groupby("category", dropna=False)
    .agg(
        gelir=("revenue", "sum"),
        sifaris_sayi=("order_id", "nunique"),
        mehsul_sayi=("quantity", "sum")
    )
    .reset_index()
    .sort_values("gelir", ascending=False)
)

if not category_summary.empty:
    card_cols = st.columns(min(3, len(category_summary)))
    for i, row in enumerate(category_summary.head(6).itertuples(index=False)):
        with card_cols[i % len(card_cols)]:
            with st.container(border=True):
                st.markdown(f"### 🛒 {row.category}")
                st.metric("Satış gəliri", f"{row.gelir:,.2f} AZN")
                st.write(f"📦 Sifariş: **{row.sifaris_sayi:,}**")
                st.write(f"🧺 Məhsul sayı: **{row.mehsul_sayi:,.0f}**")

# =========================================================
# 8. 3. GƏLİR HESABLAMASI - DETALLAR
# =========================================================
with st.expander("3. Gəlir hesablamasının izahı"):
    st.code("revenue = quantity × unit_price", language="python")
    st.write(
        "Hər məhsul sətri üçün gəlir miqdarın vahid qiymətə vurulması ilə hesablanır. "
        "Orta sifariş dəyəri isə ümumi sifariş məbləğlərinin sifariş sayına bölünməsidir."
    )
    st.dataframe(
        filtered[["order_id", "quantity", "unit_price", "revenue"]].head(20),
        use_container_width=True
    )

# =========================================================
# 9. 4. ZAMAN TRENDİ
# =========================================================
st.markdown("---")
st.markdown("## 📈 4. Zaman üzrə satış dinamikası")

monthly = (
    filtered.groupby("month")
    .agg(
        monthly_revenue=("revenue", "sum"),
        monthly_orders=("order_id", "nunique")
    )
    .reset_index()
    .sort_values("month")
)

if not monthly.empty:
    trend1, trend2 = st.columns(2)

    with trend1:
        fig_month_revenue = px.line(
            monthly, x="month", y="monthly_revenue",
            markers=True, title="Aylıq gəlir",
            labels={"month": "Ay", "monthly_revenue": "Gəlir (AZN)"}
        )
        fig_month_revenue.update_layout(
            template="plotly_white", title_x=0.05,
            paper_bgcolor="white", plot_bgcolor="white"
        )
        st.plotly_chart(fig_month_revenue, use_container_width=True)

    with trend2:
        fig_month_orders = px.bar(
            monthly, x="month", y="monthly_orders",
            title="Aylıq sifariş sayı",
            labels={"month": "Ay", "monthly_orders": "Sifariş sayı"}
        )
        fig_month_orders.update_layout(
            template="plotly_white", title_x=0.05,
            paper_bgcolor="white", plot_bgcolor="white"
        )
        st.plotly_chart(fig_month_orders, use_container_width=True)

    strongest_month = monthly.loc[monthly["monthly_revenue"].idxmax()]
    st.info(
        f"Ən güclü ay: **{strongest_month['month']}** — "
        f"{strongest_month['monthly_revenue']:,.2f} AZN gəlir. "
        "Mümkün səbəblər kampaniyalar, mövsümi tələbat, bayramlar və endirimlər ola bilər. "
        "Bunlar datasetdə ayrıca yoxlanılmadığı üçün ehtimal kimi qiymətləndirilməlidir."
    )
    st.caption(
        "Mövsümiliyi müəyyən etmək üçün bir neçə ilin eyni aylarını müqayisə etmək lazımdır. "
        "Dataset yalnız bir ili əhatə edirsə, mövsümilik barədə qəti nəticə çıxarmaq olmaz."
    )
    st.dataframe(monthly, use_container_width=True)

# =========================================================
# 10. 5. KATEQORİYA TƏHLİLİ
# =========================================================
st.markdown("---")
st.markdown("## 🛍️ 5. Kateqoriyalar üzrə satış təhlili")

cat_summary = (
    filtered.groupby("category")
    .agg(
        revenue=("revenue", "sum"),
        order_count=("order_id", "nunique"),
        quantity_sold=("quantity", "sum")
    )
    .reset_index()
    .sort_values("revenue", ascending=False)
)

c1, c2 = st.columns(2)
with c1:
    fig_cat_revenue = px.bar(
        cat_summary, x="category", y="revenue",
        title="Kateqoriyalara görə gəlir",
        labels={"category": "Kateqoriya", "revenue": "Gəlir (AZN)"}
    )
    fig_cat_revenue.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_cat_revenue, use_container_width=True)

with c2:
    fig_cat_orders = px.bar(
        cat_summary, x="category", y="order_count",
        title="Kateqoriyalara görə sifariş sayı",
        labels={"category": "Kateqoriya", "order_count": "Sifariş sayı"}
    )
    fig_cat_orders.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_cat_orders, use_container_width=True)

if not cat_summary.empty:
    top_revenue_cat = cat_summary.loc[cat_summary["revenue"].idxmax()]
    top_order_cat = cat_summary.loc[cat_summary["order_count"].idxmax()]
    st.write(
        f"Ən çox gəlir gətirən kateqoriya: **{top_revenue_cat['category']}**. "
        f"Ən çox sifariş edilən kateqoriya: **{top_order_cat['category']}**."
    )
st.dataframe(cat_summary, use_container_width=True)

# =========================================================
# 11. 6. COĞRAFİ TƏHLİL
# =========================================================
st.markdown("---")
st.markdown("## 🌍 6. Şəhərlər üzrə coğrafi təhlil")

city_orders = filtered_orders.copy()
city_orders["city"] = city_orders["city"].fillna("Naməlum")

city_summary = (
    city_orders.groupby("city")
    .agg(
        revenue=("order_revenue", "sum"),
        order_count=("order_id", "nunique"),
        average_check=("order_revenue", "mean")
    )
    .reset_index()
)
all_city_orders = city_summary["order_count"].sum()
city_summary["order_share_pct"] = (
    city_summary["order_count"] / all_city_orders * 100
    if all_city_orders else 0
)
city_summary = city_summary.sort_values("revenue", ascending=False)

fig_city = px.bar(
    city_summary, x="city", y="revenue",
    title="Şəhərlər üzrə gəlir",
    labels={"city": "Şəhər", "revenue": "Gəlir (AZN)"}
)
fig_city.update_layout(template="plotly_white", title_x=0.05)
st.plotly_chart(fig_city, use_container_width=True)

st.dataframe(
    city_summary.rename(columns={
        "city": "Şəhər",
        "revenue": "Gəlir (AZN)",
        "order_count": "Sifariş sayı",
        "average_check": "Orta çek (AZN)",
        "order_share_pct": "Sifariş payı (%)"
    }),
    use_container_width=True
)

baku_mask = city_summary["city"].astype(str).str.casefold().isin(["baku", "baki"])
baku_share = (
    city_summary.loc[baku_mask, "order_count"].sum() / all_city_orders * 100
    if all_city_orders else 0
)
st.info(f"Bakının ümumi sifarişlərdə payı: **{baku_share:.2f}%**")

# =========================================================
# 12. 7. ÇATDIRILMA PERFORMANSI
# =========================================================
st.markdown("---")
st.markdown("## 🚚 7. Çatdırılma performansı")

delivery_city = (
    filtered_orders.dropna(subset=["delivery_days"])
    .groupby("city")
    .agg(
        average_delivery=("delivery_days", "mean"),
        order_count=("order_id", "nunique")
    )
    .reset_index()
    .sort_values("average_delivery", ascending=False)
)

fig_delivery = px.bar(
    delivery_city, x="city", y="average_delivery",
    title="Şəhərlər üzrə orta çatdırılma müddəti",
    labels={"city": "Şəhər", "average_delivery": "Orta gün"}
)
fig_delivery.update_layout(template="plotly_white", title_x=0.05)
st.plotly_chart(fig_delivery, use_container_width=True)
st.dataframe(delivery_city, use_container_width=True)

city_norm = (
    filtered_orders["city"]
    .fillna("")
    .astype(str)
    .str.strip()
    .str.lower()
)

filtered_orders["city_group"] = city_norm.apply(
    lambda x: "Bakı" if x in ("baku", "baki")
    else ("Məlum deyil" if x == "" else "Region")
)
region_delivery = (
    filtered_orders.dropna(subset=["delivery_days"])
    .groupby("city_group")["delivery_days"]
    .mean()
)

if "Bakı" in region_delivery.index and "Region" in region_delivery.index:
    difference = region_delivery["Region"] - region_delivery["Bakı"]
    st.info(
        f"Regionlarda orta çatdırılma: **{region_delivery['Region']:.2f} gün**. "
        f"Bakıda: **{region_delivery['Bakı']:.2f} gün**. "
        f"Fərq (Region − Bakı): **{difference:.2f} gün**."
    )
else:
    st.caption("Bakı və region müqayisəsi üçün hər iki qrupda çatdırılma məlumatı olmalıdır.")

# =========================================================
# 13. 8. ÇATDIRILMA VƏ MÜŞTƏRİ MƏMNUNİYYƏTİ
# =========================================================
st.markdown("---")
st.markdown("## ⭐ 8. Çatdırılma müddəti və müştəri məmnuniyyəti")

satisfaction = filtered_orders.dropna(subset=["delivery_days", "rating"]).copy()

if len(satisfaction) >= 2:
    correlation = satisfaction["delivery_days"].corr(satisfaction["rating"])
    st.metric("Korrelyasiya (delivery_days və rating)", f"{correlation:.3f}")

    fig_scatter = px.scatter(
        satisfaction,
        x="delivery_days",
        y="rating",
        trendline="ols",
        title="Çatdırılma müddəti və reytinq əlaqəsi",
        labels={
            "delivery_days": "Çatdırılma müddəti (gün)",
            "rating": "Müştəri reytinqi"
        },
        hover_data=["order_id"]
    )
    fig_scatter.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_scatter, use_container_width=True)

    if correlation < -0.3:
        st.write("Mənfi əlaqə müşahidə olunur: çatdırılma müddəti artdıqca reytinq azalmağa meyllidir.")
    elif correlation > 0.3:
        st.write("Müsbət əlaqə müşahidə olunur: çatdırılma müddəti artdıqca reytinq də artmağa meyllidir.")
    else:
        st.write("Güclü xətti əlaqə görünmür. Korrelyasiya səbəb-nəticə əlaqəsi demək deyil.")
else:
    st.warning("Korrelyasiya hesablamaq üçün ən azı iki tam çatdırılma və reytinq qeydi lazımdır.")

# =========================================================
# 14. 9. MÜŞTƏRİ SEQMENTLƏRİ
# =========================================================
st.markdown("---")
st.markdown("## 👥 9. Müştəri yaş qrupları")

# 36–50 və 50+ aralığında 50 yaşın iki qrupa düşməməsi üçün
# 36–49 və 50+ istifadə edilir.
age_data = filtered.dropna(subset=["customer_age"]).copy()
age_data["age_group"] = pd.cut(
    age_data["customer_age"],
    bins=[17, 25, 35, 49, float("inf")],
    labels=["18–25", "26–35", "36–49", "50+"]
)

age_summary = (
    age_data.groupby("age_group", observed=False)
    .agg(
        revenue=("revenue", "sum"),
        order_count=("order_id", "nunique"),
        average_line_value=("revenue", "mean")
    )
    .reset_index()
)

age_orders = filtered_orders.dropna(subset=["customer_age"]).copy()
age_orders["age_group"] = pd.cut(
    age_orders["customer_age"],
    bins=[17, 25, 35, 49, float("inf")],
    labels=["18–25", "26–35", "36–49", "50+"]
)
age_order_avg = (
    age_orders.groupby("age_group", observed=False)["order_revenue"]
    .mean()
    .rename("average_order_value")
    .reset_index()
)
age_summary = age_summary.merge(age_order_avg, on="age_group", how="left")

age1, age2 = st.columns(2)
with age1:
    fig_age = px.bar(
        age_summary, x="age_group", y="order_count",
        title="Yaş qrupları üzrə sifariş sayı",
        labels={"age_group": "Yaş qrupu", "order_count": "Sifariş sayı"}
    )
    fig_age.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_age, use_container_width=True)

with age2:
    fig_age_avg = px.bar(
        age_summary, x="age_group", y="average_order_value",
        title="Yaş qrupları üzrə orta sifariş dəyəri",
        labels={"age_group": "Yaş qrupu", "average_order_value": "Orta sifariş (AZN)"}
    )
    fig_age_avg.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_age_avg, use_container_width=True)

st.markdown("**Yaş qruplarının seçdiyi kateqoriyalar**")
age_category = (
    age_data.groupby(["age_group", "category"], observed=False)
    .size()
    .reset_index(name="sətir sayı")
)
if not age_category.empty:
    fig_age_cat = px.bar(
        age_category, x="age_group", y="sətir sayı",
        color="category", barmode="group",
        title="Yaş qrupları və kateqoriya seçimi",
        labels={"age_group": "Yaş qrupu", "sətir sayı": "Məhsul sətri sayı"}
    )
    fig_age_cat.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_age_cat, use_container_width=True)

st.markdown("**Yaş qrupları və ödəniş üsulları**")
age_payment = (
    age_data.groupby(["age_group", "payment_method"], observed=False)
    .size()
    .reset_index(name="sətir sayı")
)
if not age_payment.empty:
    fig_age_payment = px.bar(
        age_payment, x="age_group", y="sətir sayı",
        color="payment_method", barmode="group",
        title="Yaş qruplarına görə ödəniş üsulları",
        labels={"age_group": "Yaş qrupu", "sətir sayı": "Məhsul sətri sayı"}
    )
    fig_age_payment.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_age_payment, use_container_width=True)

st.dataframe(age_summary, use_container_width=True)
st.caption("Qeyd: Tapşırıqda 36–50 və 50+ aralıqları üst-üstə düşür. 50 yaşın iki qrupa düşməməsi üçün 36–49 və 50+ götürülüb.")

# =========================================================
# 15. 10. ÖDƏNİŞ ÜSULLARI
# =========================================================
st.markdown("---")
st.markdown("## 💳 10. Ödəniş üsullarının təhlili")

payment_summary = (
    filtered_orders.groupby("payment_method")
    .agg(
        order_count=("order_id", "nunique"),
        revenue=("order_revenue", "sum")
    )
    .reset_index()
)
payment_total = payment_summary["order_count"].sum()
payment_summary["share_pct"] = (
    payment_summary["order_count"] / payment_total * 100
    if payment_total else 0
)

p1, p2 = st.columns(2)
with p1:
    fig_payment_share = px.pie(
        payment_summary,
        names="payment_method",
        values="order_count",
        hole=0.45,
        title="Ödəniş üsullarının sifariş payı"
    )
    fig_payment_share.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_payment_share, use_container_width=True)

with p2:
    fig_payment_revenue = px.bar(
        payment_summary,
        x="payment_method",
        y="revenue",
        title="Ödəniş üsuluna görə gəlir",
        labels={"payment_method": "Ödəniş üsulu", "revenue": "Gəlir (AZN)"}
    )
    fig_payment_revenue.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_payment_revenue, use_container_width=True)

st.markdown("**Ödəniş üsulu və kateqoriya əlaqəsi**")
payment_category = (
    filtered.groupby(["payment_method", "category"])
    .size()
    .reset_index(name="sətir sayı")
)
if not payment_category.empty:
    fig_pc = px.bar(
        payment_category,
        x="payment_method",
        y="sətir sayı",
        color="category",
        barmode="group",
        title="Ödəniş üsulları üzrə kateqoriya bölgüsü",
        labels={"payment_method": "Ödəniş üsulu", "sətir sayı": "Məhsul sətri sayı"}
    )
    fig_pc.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_pc, use_container_width=True)

st.markdown("**Ödəniş üsulu və şəhər əlaqəsi**")
payment_city = (
    filtered.groupby(["city", "payment_method"])
    .size()
    .reset_index(name="sətir sayı")
)
if not payment_city.empty:
    fig_pcity = px.bar(
        payment_city,
        x="city",
        y="sətir sayı",
        color="payment_method",
        barmode="group",
        title="Şəhərlər üzrə ödəniş üsulları",
        labels={"city": "Şəhər", "sətir sayı": "Məhsul sətri sayı"}
    )
    fig_pcity.update_layout(template="plotly_white", title_x=0.05)
    st.plotly_chart(fig_pcity, use_container_width=True)

st.markdown("**Ödəniş üsulu və yaş qrupu əlaqəsi**")
if not age_payment.empty:
    st.dataframe(
        age_payment.rename(columns={
            "age_group": "Yaş qrupu",
            "payment_method": "Ödəniş üsulu",
            "sətir sayı": "Məhsul sətri sayı"
        }),
        use_container_width=True
    )

st.dataframe(payment_summary, use_container_width=True)

# =========================================================
# 16. TƏMİZLƏNMİŞ DATA YÜKLƏMƏ
# =========================================================
st.markdown("---")
st.markdown("## 📥 Məlumatların yüklənməsi")

csv_data = df.to_csv(index=False).encode("utf-8-sig")
st.download_button(
    label="⬇️ Təmizlənmiş dataset-i yüklə",
    data=csv_data,
    file_name="orders_cleaned.csv",
    mime="text/csv"
)

st.caption("DİV Store · E-commerce Sales Analysis")
