"""Tableau de bord Mbongo Analytics (Streamlit + BigQuery).

Lancement local : streamlit run dashboard/app.py
Les identifiants viennent de st.secrets (Streamlit Cloud) ou de
GOOGLE_APPLICATION_CREDENTIALS (poste local / Docker).
"""

from __future__ import annotations

import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from google.cloud import bigquery

st.set_page_config(page_title="Mbongo Analytics", layout="wide")

# Palette catégorielle validée (ordre fixe) et texte.
CREDIT = "#257de0"  # slot 1
DEBIT = "#f47230"  # slot 2
TEXT_2 = "#666666"
GRID = "#e8e8e6"

OPERATION_LABELS = {
    "retrait_carte": "Retrait par carte",
    "depot_especes": "Dépôt en espèces",
    "virement_recu": "Virement reçu",
    "retrait_especes": "Retrait en espèces",
    "virement_emis": "Virement émis",
    "operation_interne": "Opération interne (intérêts, frais)",
}


def _setting(name: str, default: str | None = None) -> str | None:
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:  # pas de fichier secrets en local
        pass
    return os.getenv(name, default)


@st.cache_resource
def get_client() -> bigquery.Client:
    project = _setting("GCP_PROJECT_ID")
    try:
        if "gcp_service_account" in st.secrets:
            from google.oauth2 import service_account

            creds = service_account.Credentials.from_service_account_info(
                dict(st.secrets["gcp_service_account"])
            )
            return bigquery.Client(project=project, credentials=creds)
    except Exception:
        pass
    return bigquery.Client(project=project)


def table(name: str) -> str:
    project = _setting("GCP_PROJECT_ID")
    dataset = _setting("BQ_DATASET_MARTS", "mbongo_marts")
    return f"`{project}.{dataset}.{name}`"


@st.cache_data(ttl=3600, show_spinner="Lecture de BigQuery...")
def load_monthly() -> pd.DataFrame:
    sql = f"select * from {table('mart_monthly_activity')}"
    df = get_client().query(sql).to_dataframe()
    df["month_start"] = pd.to_datetime(df["month_start"])
    return df


@st.cache_data(ttl=3600)
def load_risk() -> pd.DataFrame:
    return get_client().query(f"select * from {table('mart_district_risk')}").to_dataframe()


@st.cache_data(ttl=3600)
def load_scores() -> pd.DataFrame | None:
    try:
        sql = f"""
            select s.*, d.district_name, d.region
            from {table("mart_loan_risk_scores")} s
            left join {table("dim_district")} d on d.district_id = s.branch_district_id
            order by default_probability desc
        """
        return get_client().query(sql).to_dataframe()
    except Exception:
        return None  # modèle BigQuery ML pas encore entraîné


def style(fig: go.Figure, height: int = 360) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=8, b=8),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(color="#191919", size=13),
        legend=dict(orientation="h", y=1.08, x=0, title=None),
        hoverlabel=dict(bgcolor="white"),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=TEXT_2))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=TEXT_2))
    return fig


def money(x: float) -> str:
    """Format français : espace pour les milliers, virgule pour les décimales."""

    def fr(value: float, digits: int) -> str:
        return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")

    if abs(x) >= 1e9:
        return fr(x / 1e9, 2) + " Md"
    if abs(x) >= 1e6:
        return fr(x / 1e6, 1) + " M"
    return fr(x, 0)


# ------------------------------------------------------------------ page
st.title("Mbongo Analytics")
st.caption(
    "Activité et risque de crédit d'une banque de détail, 1993 à 1998. "
    "Données réelles anonymisées (PKDD'99), montants en couronnes tchèques (CZK)."
)

try:
    monthly = load_monthly()
    risk = load_risk()
except Exception as exc:  # identifiants absents ou tables pas encore créées
    st.error(
        "Impossible de lire BigQuery. Vérifiez GCP_PROJECT_ID, les identifiants "
        "et que `make run` a bien construit les tables."
    )
    st.exception(exc)
    st.stop()

# Filtres : une seule rangée au-dessus des graphiques.
c1, c2, c3 = st.columns([2, 2, 3])
years = sorted(monthly["month_start"].dt.year.unique())
with c1:
    year_range = st.select_slider("Période", options=years, value=(years[0], years[-1]))
with c2:
    regions = sorted(monthly["region"].dropna().unique())
    chosen_regions = st.multiselect("Régions", regions, placeholder="Toutes les régions")
with c3:
    ops = sorted(monthly["operation_type"].dropna().unique())
    chosen_ops = st.multiselect(
        "Types d'opération",
        ops,
        format_func=lambda o: OPERATION_LABELS.get(o, o),
        placeholder="Toutes les opérations",
    )

mask = monthly["month_start"].dt.year.between(*year_range)
if chosen_regions:
    mask &= monthly["region"].isin(chosen_regions)
if chosen_ops:
    mask &= monthly["operation_type"].isin(chosen_ops)
view = monthly[mask]

risk_view = risk[risk["region"].isin(chosen_regions)] if chosen_regions else risk

# Chiffres clés
k1, k2, k3, k4 = st.columns(4)
k1.metric("Transactions", f"{int(view['nb_transactions'].sum()):,}".replace(",", " "))
k2.metric("Montant total", money(view["total_amount"].sum()) + " CZK")
k3.metric("Flux net (entrées - sorties)", money(view["net_flow"].sum()) + " CZK")
loans = risk_view["nb_loans"].sum()
rate = risk_view["nb_defaults"].sum() / loans if loans else 0
rate_text = f"{rate * 100:.1f} %".replace(".", ",")
k4.metric("Prêts en défaut", rate_text, help="Statuts B (terminé impayé) et D (en retard)")

st.divider()

# 1. Évolution dans le temps
st.subheader("Entrées et sorties d'argent par mois")
by_month = (
    view.groupby(["month_start", "direction"], as_index=False)["total_amount"]
    .sum()
    .pivot(index="month_start", columns="direction", values="total_amount")
    .fillna(0)
    .reset_index()
)
fig = go.Figure()
for col, name, color in (("credit", "Entrées (crédits)", CREDIT), ("debit", "Sorties (débits)", DEBIT)):
    if col in by_month:
        fig.add_trace(
            go.Scatter(
                x=by_month["month_start"],
                y=by_month[col],
                name=name,
                mode="lines",
                line=dict(color=color, width=2),
                hovertemplate="%{x|%b %Y}<br>" + name + " : %{y:,.0f} CZK<extra></extra>",
            )
        )
fig.update_layout(hovermode="x unified")
st.plotly_chart(style(fig), use_container_width=True)
st.caption("Survolez la courbe pour lire les montants d'un mois précis.")

# 2. Répartition par type d'opération
left, right = st.columns(2)
with left:
    st.subheader("Montant par type d'opération")
    by_op = view.groupby("operation_type", as_index=False)["total_amount"].sum()
    by_op["label"] = by_op["operation_type"].map(lambda o: OPERATION_LABELS.get(o, o))
    by_op = by_op.sort_values("total_amount")
    fig2 = px.bar(by_op, x="total_amount", y="label", orientation="h")
    fig2.update_traces(
        marker_color=CREDIT,
        hovertemplate="%{y}<br>%{x:,.0f} CZK<extra></extra>",
    )
    fig2.update_layout(xaxis_title=None, yaxis_title=None, bargap=0.35)
    st.plotly_chart(style(fig2), use_container_width=True)

# 3. Risque de crédit par région
with right:
    st.subheader("Taux de défaut des prêts par région")
    by_region = risk_view.groupby("region", as_index=False)[["nb_loans", "nb_defaults"]].sum()
    by_region["default_rate"] = by_region["nb_defaults"] / by_region["nb_loans"]
    by_region = by_region.sort_values("default_rate")
    fig3 = px.bar(
        by_region, x="default_rate", y="region", orientation="h", custom_data=["nb_defaults", "nb_loans"]
    )
    fig3.update_traces(
        marker_color=CREDIT,
        hovertemplate="%{y}<br>%{x:.1%} en défaut<br>%{customdata[0]} prêts sur "
        "%{customdata[1]}<extra></extra>",
    )
    fig3.update_layout(xaxis_title=None, yaxis_title=None, bargap=0.35)
    fig3.update_xaxes(tickformat=".0%")
    st.plotly_chart(style(fig3), use_container_width=True)

st.subheader("Districts les plus exposés")
top = (
    risk_view[risk_view["nb_loans"] >= 5]
    .sort_values("default_rate", ascending=False)
    .head(10)[
        [
            "district_name",
            "region",
            "nb_loans",
            "default_rate",
            "amount_at_risk",
            "unemployment_rate_96",
            "avg_salary",
        ]
    ]
)
st.dataframe(
    top,
    hide_index=True,
    use_container_width=True,
    column_config={
        "district_name": "District",
        "region": "Région",
        "nb_loans": "Prêts",
        "default_rate": st.column_config.NumberColumn("Taux de défaut", format="%.1f%%"),
        "amount_at_risk": st.column_config.NumberColumn("Montant à risque (CZK)", format="%d"),
        "unemployment_rate_96": st.column_config.NumberColumn("Chômage 1996 (%)", format="%.2f"),
        "avg_salary": st.column_config.NumberColumn("Salaire moyen", format="%d"),
    },
)
st.caption("Seuls les districts avec au moins 5 prêts sont classés.")

# 4. Bonus BigQuery ML
scores = load_scores()
if scores is not None and not scores.empty:
    st.subheader("Prêts en cours à surveiller (modèle BigQuery ML)")
    st.caption(
        "Probabilité de défaut estimée par une régression logistique entraînée sur les "
        "prêts terminés, à partir du comportement du compte avant l'octroi du prêt."
    )
    shown = scores.head(15).copy()
    shown["default_probability"] = shown["default_probability"] * 100
    st.dataframe(
        shown[["loan_id", "district_name", "status_label", "amount", "default_probability"]],
        hide_index=True,
        use_container_width=True,
        column_config={
            "loan_id": "Prêt",
            "district_name": "District",
            "status_label": "Statut actuel",
            "amount": st.column_config.NumberColumn("Montant (CZK)", format="%d"),
            "default_probability": st.column_config.ProgressColumn(
                "Risque de défaut", format="%.0f%%", min_value=0, max_value=100
            ),
        },
    )

with st.expander("Voir les données agrégées (tableau)"):
    st.dataframe(view, hide_index=True, use_container_width=True)
