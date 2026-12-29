from pathlib import Path
import sys
import os
import logging

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

st.set_page_config(
    page_title="CommerceIQ",
    page_icon=":material/monitoring:",
    layout="wide",
    initial_sidebar_state="expanded"
)

from dashboard.components.theme import apply_theme
from dashboard.components.database import (
    database_health,
    query_data
)
from dashboard.components.filters import render_filters
from dashboard.views import (
    executive,
    sales,
    customers,
    products_sellers,
    logistics,
    predictive,
    ai_assistant
)

apply_theme()

st.sidebar.title("CommerceIQ")
st.sidebar.caption(
    "AI-Powered E-Commerce and Logistics Intelligence"
)

health = database_health()

if health["connected"]:

    st.sidebar.success("PostgreSQL connected")

    st.sidebar.caption(
        f"{health['views']} analytical views available"
    )

else:

    st.error(
        "Database connection unavailable. "
        "Verify the CommerceIQ PostgreSQL configuration."
    )

    st.stop()

navigation = {
    "Executive Overview": executive,
    "Sales and Revenue": sales,
    "Customer Intelligence": customers,
    "Product and Seller Analytics": products_sellers,
    "Logistics and Operations": logistics,
    "Predictive Analytics": predictive,
    "AI Business Assistant": ai_assistant
}

selected_page = st.sidebar.radio(
    "Navigation",
    list(navigation.keys()),
    key="navigation"
)

filters = render_filters()

if st.sidebar.button("Refresh data"):

    query_data.clear()
    st.rerun()

st.sidebar.divider()
st.sidebar.caption("Dataset: Olist historical e-commerce")
st.sidebar.caption("Currency: Brazilian Real (BRL)")
st.sidebar.caption("CommerceIQ | v1.0.0-rc.1")

try:

    navigation[selected_page].render(filters)

except Exception as error:

    st.error(
        "The selected dashboard could not be rendered."
    )

    logging.getLogger(__name__).exception(
        "Dashboard rendering failed"
    )

    if os.getenv("COMMERCEIQ_DEBUG") == "1":
        with st.expander("Development error details"):
            st.exception(error)
