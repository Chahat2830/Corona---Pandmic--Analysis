# app.py
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import pycountry
from io import BytesIO

# -------------------------
# STREAMLIT PAGE CONFIG
# -------------------------
st.set_page_config(
    page_title="COVID-19 Dashboard ",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS to nudge dark background further (optional)
st.markdown(
    """
    <style>
    .stApp { background-color: #0e1117; color: #d7dde5; }
    .stButton>button { background-color: #1f2937; color: #e6eef8; }
    </style>
    """,
    unsafe_allow_html=True,
)

# Plotly default theme for dark
PLOTLY_TEMPLATE = "plotly_dark"

# -------------------------
# DATA LOADING & CLEANING
# -------------------------
@st.cache_data(show_spinner=True)
def load_and_prepare(path: str = "COVID-19 Coronavirus.csv"):
    df = pd.read_csv(path)
    # unify column names (replace non-breaking spaces and strip)
    df.columns = df.columns.str.replace('\xa0', ' ', regex=False).str.strip()
    # rename common messy names to clean ones
    rename_map = {
        'ISO 3166-1 alpha-3 CODE': 'Country_Code',
        'Total Cases': 'Total_Cases',
        'Total Deaths': 'Total_Deaths',
        'Tot Cases//1M pop': 'Cases_per_Million',
        'Tot Deaths/1M pop': 'Deaths_per_Million',
        'Death percentage': 'Death_Percentage'
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

    # ensure numeric columns are numeric
    num_cols = ['Population', 'Total_Cases', 'Total_Deaths',
                'Cases_per_Million', 'Deaths_per_Million', 'Death_Percentage']
    for c in num_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0)

    # fill continent if missing as 'Unknown'
    if 'Continent' in df.columns:
        df['Continent'] = df['Continent'].fillna('Unknown')
    else:
        df['Continent'] = 'Unknown'

    # create iso fallback using pycountry if Country_Code is missing/invalid
    if 'Country_Code' not in df.columns or df['Country_Code'].isna().all():
        def get_iso(name):
            try:
                return pycountry.countries.lookup(name).alpha_3
            except Exception:
                return None
        df['Country_Code'] = df['Country'].apply(get_iso)

    # safety: fillna zeros for totals where sensible
    for c in ['Total_Cases','Total_Deaths','Cases_per_Million','Deaths_per_Million','Death_Percentage']:
        if c in df.columns:
            df[c] = df[c].fillna(0)

    return df

# -------------------------
# HELPERS
# -------------------------
def fmt(n):
    try:
        return f"{int(n):,}"
    except:
        return str(n)

def to_excel_bytes(df):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name="data")
        writer.save()
    return output.getvalue()

# -------------------------
# MAIN
# -------------------------
df = load_and_prepare("COVID-19 Coronavirus.csv")

st.title("🌑 COVID-19 Dashboard ")
st.markdown("**Interactive global & country-level analysis** — per-capita metrics, maps, and outlier detection.")

# SIDEBAR FILTERS
with st.sidebar:
    st.header("Filters")
    continents = ["All"] + sorted(df['Continent'].dropna().unique().tolist())
    selected_continent = st.selectbox("Continent", continents, index=0)
    country_list = sorted(df['Country'].dropna().unique().tolist())
    selected_country = st.selectbox("Select a country (for drilldown)", ["All"] + country_list)
    per_million_toggle = st.checkbox("Show per-capita (per million) colors on map", value=False)
    download_data = st.checkbox("Show filtered dataset & download", value=False)

# apply continent filter
if selected_continent != "All":
    df_filtered = df[df['Continent'] == selected_continent].copy()
else:
    df_filtered = df.copy()

# -------------------------
# KPI ROW
# -------------------------
st.markdown("### Key Performance Indicators")
k1, k2, k3, k4 = st.columns([2,2,2,2], gap="small")

total_cases = df_filtered['Total_Cases'].sum()
total_deaths = df_filtered['Total_Deaths'].sum()
avg_death_pct = df_filtered['Death_Percentage'].replace(0, np.nan).dropna()
avg_death_pct = round(avg_death_pct.mean(), 2) if not avg_death_pct.empty else 0.0
cases_per_million_avg = round(df_filtered['Cases_per_Million'].mean(), 1)

k1.metric("🌐 Total Cases", fmt(total_cases))
k2.metric("⚰️ Total Deaths", fmt(total_deaths))
k3.metric("📉 Avg Death % (mean)", f"{avg_death_pct}%")
k4.metric("🧭 Avg Cases per Million", f"{cases_per_million_avg:,}")

st.markdown("---")

# -------------------------
# TABS: Overall | Maps | Country
# -------------------------
tabs = st.tabs(["Overall Analysis", "World Map", "Country Drilldown", "Data"])

# ---------- Overall Analysis ----------
with tabs[0]:
    st.subheader("Overall Analysis — Global & Continental Views")

    # 1. Cases vs Deaths per Continent (grouped bar)
    cont_sum = df_filtered.groupby('Continent')[['Total_Cases','Total_Deaths']].sum().reset_index()
    fig1 = px.bar(cont_sum, x='Continent', y=['Total_Cases','Total_Deaths'],
                  barmode='group',
                  title='Cases vs Deaths by Continent',
                  template=PLOTLY_TEMPLATE)
    st.plotly_chart(fig1, use_container_width=True)

    # 2. Top 10 countries by Total Cases
    st.markdown("#### Top 10 Countries — Total Cases")
    top10_cases = df_filtered.nlargest(10, 'Total_Cases')
    fig2 = px.bar(top10_cases.sort_values('Total_Cases'), x='Total_Cases', y='Country',
                  orientation='h', title='Top 10 Countries by Total Cases', template=PLOTLY_TEMPLATE,
                  text='Total_Cases')
    fig2.update_traces(texttemplate='%{text:,}', textposition='outside')
    st.plotly_chart(fig2, use_container_width=True)

    # 3. Top 10 countries by Cases per Million
    st.markdown("#### Top 10 Countries — Cases per Million")
    if 'Cases_per_Million' in df_filtered.columns:
        top10_pm = df_filtered.nlargest(10, 'Cases_per_Million')
        fig3 = px.bar(top10_pm.sort_values('Cases_per_Million'), x='Cases_per_Million', y='Country',
                      orientation='h', title='Top 10 Countries by Cases per Million', template=PLOTLY_TEMPLATE,
                      text='Cases_per_Million')
        fig3.update_traces(texttemplate='%{text:.0f}', textposition='outside')
        st.plotly_chart(fig3, use_container_width=True)

    # 4. Scatter: Cases vs Deaths (outlier detection)
    st.markdown("#### Outlier Detection — Cases vs Deaths")
    fig4 = px.scatter(df_filtered, x='Total_Cases', y='Total_Deaths', size='Population',
                      hover_name='Country', color='Continent', title='Deaths vs Cases (bubble = population)',
                      template=PLOTLY_TEMPLATE)
    st.plotly_chart(fig4, use_container_width=True)

    # 5. Continent share pie
    st.markdown("#### Share of Global Cases by Continent")
    cont_share = cont_sum[['Continent','Total_Cases']].copy()
    fig5 = px.pie(cont_share, names='Continent', values='Total_Cases',
                  title='Share of Total Cases by Continent', template=PLOTLY_TEMPLATE)
    st.plotly_chart(fig5, use_container_width=True)

# ---------- World Map ----------
with tabs[1]:
    st.subheader("Global Choropleth Map")
    map_color = 'Cases_per_Million' if per_million_toggle and 'Cases_per_Million' in df.columns else 'Total_Cases'
    st.markdown(f"Map coloring: **{map_color}**")

    # Ensure country codes exist (Plotly requires ISO-3)
    map_df = df_filtered.copy()
    missing_codes = map_df['Country_Code'].isna().sum()
    if missing_codes > 0:
        st.warning(f"{missing_codes} countries missing ISO-3 codes — these won't appear on the choropleth.")

    fig_map = px.choropleth(map_df, locations='Country_Code', color=map_color,
                            hover_name='Country', projection='natural earth',
                            title=f"World Map — {map_color.replace('_',' ')}",
                            template=PLOTLY_TEMPLATE,
                            color_continuous_scale=px.colors.sequential.Viridis)
    fig_map.update_layout(margin={"r":0,"t":40,"l":0,"b":0})
    st.plotly_chart(fig_map, use_container_width=True)

# ---------- Country Drilldown ----------
with tabs[2]:
    st.subheader("Country-wise Analysis & Comparison")

    # country selection fallback to sidebar selection
    if selected_country != "All":
        country = selected_country
    else:
        country = st.selectbox("Pick a country for detailed view", ["Select"] + country_list)
        if country == "Select":
            country = None

    if country:
        cd = df[df['Country'].str.lower() == country.lower()].copy()
        if cd.empty:
            st.error("Country not found in dataset.")
        else:
            c = cd.iloc[0]  # single row per country in this dataset
            # KPIs for selected country
            st.markdown(f"### Overview — {c['Country']}")
            c1, c2, c3 = st.columns(3)
            c1.metric("Total Cases", fmt(c['Total_Cases']))
            c2.metric("Total Deaths", fmt(c['Total_Deaths']))
            c3.metric("Cases per Million", fmt(c.get('Cases_per_Million', 0)))

            # Table of country row
            st.markdown("#### Raw country data")
            st.dataframe(cd.T, use_container_width=True)

            # Comparison vs Global Avg
            st.markdown("#### Selected Country vs Global Average")
            global_avg = df.mean(numeric_only=True)
            compare_df = pd.DataFrame({
                "Metric": ["Cases_per_Million","Deaths_per_Million","Death_Percentage"],
                "Selected": [c.get('Cases_per_Million',0), c.get('Deaths_per_Million',0), c.get('Death_Percentage',0)],
                "Global_Avg": [global_avg.get('Cases_per_Million',0), global_avg.get('Deaths_per_Million',0), round(global_avg.get('Death_Percentage',0),2)]
            })
            fig_comp = px.bar(compare_df, x='Metric', y=['Selected','Global_Avg'], barmode='group',
                              title=f"{c['Country']} vs Global Avg", template=PLOTLY_TEMPLATE)
            st.plotly_chart(fig_comp, use_container_width=True)

            # Scatter: per million position
            if 'Cases_per_Million' in df.columns and 'Deaths_per_Million' in df.columns:
                st.markdown("#### Per-million position vs other countries")
                fig_pos = px.scatter(df, x='Cases_per_Million', y='Deaths_per_Million',
                                     size='Population', hover_name='Country', color='Continent',
                                     title='Per-million Comparison (bubble = population)',
                                     template=PLOTLY_TEMPLATE)
                # highlight selected country: add a trace for it
                fig_pos.add_scatter(x=[c['Cases_per_Million']], y=[c['Deaths_per_Million']],
                                    mode='markers+text', marker=dict(size=18, color='red'),
                                    text=[c['Country']], textposition='top center', name='Selected')
                st.plotly_chart(fig_pos, use_container_width=True)

# ---------- Data Tab ----------
with tabs[3]:
    st.subheader("Dataset (filtered)")
    st.write(f"Showing {len(df_filtered)} rows")
    st.dataframe(df_filtered, use_container_width=True)

    if download_data:
        st.markdown("#### Download filtered dataset")
        excel_bytes = to_excel_bytes(df_filtered)
        st.download_button(label="📥 Download Excel", data=excel_bytes, file_name="covid_filtered.xlsx")

st.markdown("---")
st.caption("Dashboard built with Plotly and Streamlit — Dark Theme")
