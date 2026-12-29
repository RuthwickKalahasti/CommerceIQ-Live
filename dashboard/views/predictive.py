from pathlib import Path
import json
import os

import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from dashboard.components.theme import page_header
from dashboard.components.metrics import (
    currency,
    number,
    percentage,
    decimal,
    metric_row
)
from dashboard.components.charts import show_chart
from dashboard.components.analytics import display_table

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports" / "ml"


@st.cache_data(ttl=300, show_spinner=False)
def read_csv(filename):
    return pd.read_csv(REPORTS / filename)


@st.cache_data(ttl=300, show_spinner=False)
def read_metadata(filename):
    return json.loads(
        (REPORTS / filename).read_text(
            encoding="utf-8"
        )
    )


def percent(value):
    if value is None:
        return "N/A"
    return f"{value * 100:.2f}%"


def readable(value):
    return str(value).replace("_", " ").title()


def forecasting():

    metadata = read_metadata(
        "forecast_metadata.json"
    )

    history = read_csv(
        "forecast_historical_data.csv"
    )

    future = read_csv(
        "sales_forecast.csv"
    )

    test = read_csv(
        "forecast_test_predictions.csv"
    )

    comparison = read_csv(
        "forecast_model_comparison.csv"
    )

    metrics = metadata["test_metrics"]
    baseline = metadata["baseline_test_metrics"]

    history["month"] = pd.to_datetime(
        history["month"]
    )

    future["month"] = pd.to_datetime(
        future["month"]
    )

    test["month"] = pd.to_datetime(
        test["month"]
    )

    st.subheader("Sales forecasting")

    metric_row([
        {
            "label": "Selected model",
            "value": readable(
                metadata["selected_model"]
            )
        },
        {
            "label": "Test MAPE",
            "value": percentage(
                metrics["mape_pct"]
            )
        },
        {
            "label": "Baseline MAPE",
            "value": percentage(
                baseline["mape_pct"]
            )
        },
        {
            "label": "3-month forecast",
            "value": currency(
                future["forecast_gmv"].sum()
            )
        }
    ])

    if metrics["mae"] > baseline["mae"]:
        st.warning(
            "The selected forecasting model "
            "underperformed the naive baseline "
            "on independent test data. "
            "Predictions are experimental and "
            "not suitable for production decisions."
        )

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=history["month"],
        y=history["delivered_gmv"],
        name="Historical GMV",
        mode="lines+markers",
        line=dict(
            color="#38BDF8",
            width=3
        )
    ))

    forecast_x = [
        history["month"].iloc[-1]
    ] + future["month"].tolist()

    forecast_y = [
        history["delivered_gmv"].iloc[-1]
    ] + future["forecast_gmv"].tolist()

    fig.add_trace(go.Scatter(
        x=forecast_x,
        y=forecast_y,
        name="Experimental forecast",
        mode="lines+markers",
        line=dict(
            color="#FBBF24",
            width=3,
            dash="dash"
        )
    ))

    fig.add_vline(
        x=history["month"].iloc[-1].timestamp() * 1000,
        line_dash="dot",
        line_color="#94A3B8"
    )

    fig.update_layout(
        title="Historical GMV and three-month forecast",
        xaxis_title="Historical month",
        yaxis_title="Delivered GMV (BRL)"
    )

    show_chart(fig, "ml_forecast_history", 440)

    st.caption(
        "Forecast horizon: September-November 2018. "
        "This is a historical experiment, "
        "not a prediction of current sales."
    )

    st.subheader("Independent test performance")

    fig = go.Figure()

    for column, label, color in [
        (
            "actual_gmv",
            "Actual GMV",
            "#38BDF8"
        ),
        (
            "predicted_gmv",
            "Selected model",
            "#FBBF24"
        ),
        (
            "naive_baseline_gmv",
            "Naive baseline",
            "#2DD4BF"
        )
    ]:

        fig.add_trace(go.Scatter(
            x=test["month"],
            y=test[column],
            name=label,
            mode="lines+markers",
            line=dict(
                color=color,
                width=3
            )
        ))

    fig.update_layout(
        title="Actual versus predicted GMV",
        xaxis_title="Test month",
        yaxis_title="Delivered GMV (BRL)"
    )

    show_chart(fig, "ml_forecast_test")

    successful = comparison[
        comparison["status"] == "success"
    ].copy()

    successful["model_label"] = (
        successful["model"].map(readable)
    )

    fig = px.bar(
        successful.sort_values("mae"),
        x="model_label",
        y="mae",
        color="model_label",
        title="Validation model comparison",
        labels={
            "mae": "Mean absolute error (BRL)",
            "model_label": "Forecasting model"
        }
    )

    fig.update_layout(showlegend=False)

    show_chart(fig, "ml_forecast_comparison")

    st.caption(
        "Lower MAE indicates better forecasting "
        "performance on the validation dataset."
    )

    with st.expander("Forecast predictions"):
        display_table(
            future,
            "ml_forecast_export"
        )

    with st.expander("Model comparison data"):
        display_table(
            comparison,
            "ml_forecast_comparison_export"
        )

    with st.expander("Independent test results"):
        display_table(
            test,
            "ml_forecast_test_export"
        )

    with st.expander("Forecast limitations"):
        for limitation in metadata["limitations"]:
            st.write("- " + limitation)


def anomalies():

    metadata = read_metadata(
        "anomaly_metadata.json"
    )

    data = read_csv(
        "weekly_anomaly_results.csv"
    )

    data["week"] = pd.to_datetime(
        data["week"]
    )

    st.subheader("Weekly business anomaly detection")

    metric_row([
        {
            "label": "Weekly observations",
            "value": number(
                metadata["total_weeks"]
            )
        },
        {
            "label": "Combined flags",
            "value": number(
                metadata["total_combined_anomalies"]
            )
        },
        {
            "label": "Holdout flags",
            "value": number(
                metadata["holdout_combined_anomalies"]
            )
        },
        {
            "label": "Holdout weeks",
            "value": number(
                metadata["holdout_weeks"]
            )
        }
    ])

    feature_labels = {
        "delivered_gmv": "Delivered GMV",
        "total_orders": "Total orders",
        "average_order_value": "Average order value",
        "cancellation_rate_pct": "Cancellation rate (%)",
        "late_delivery_rate_pct": "Late delivery rate (%)"
    }

    period = st.radio(
        "Evaluation period",
        ["All weeks", "Holdout only"],
        horizontal=True,
        key="ml_anomaly_period"
    )

    metric = st.selectbox(
        "Business metric",
        options=list(feature_labels),
        format_func=lambda x: feature_labels[x],
        key="ml_anomaly_metric"
    )

    if period == "Holdout only":
        data = data[
            data["evaluation_period"] == "holdout"
        ].copy()

    flags = data[
        data["combined_anomaly"] == True
    ].copy()

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=data["week"],
        y=data[metric],
        name=feature_labels[metric],
        mode="lines",
        line=dict(
            color="#38BDF8",
            width=2
        )
    ))

    fig.add_trace(go.Scatter(
        x=flags["week"],
        y=flags[metric],
        name="Combined anomaly flag",
        mode="markers",
        marker=dict(
            color="#F87171",
            size=10,
            symbol="diamond"
        ),
        customdata=flags[
            ["anomaly_indicators"]
        ].fillna("").to_numpy(),
        hovertemplate=(
            "Week: %{x}<br>"
            "Value: %{y:,.2f}<br>"
            "%{customdata[0]}"
            "<extra></extra>"
        )
    ))

    fig.update_layout(
        title=(
            feature_labels[metric]
            + " and flagged weeks"
        ),
        xaxis_title="Purchase week",
        yaxis_title=feature_labels[metric]
    )

    show_chart(fig, "ml_anomaly_timeline", 440)

    st.caption(
        "Markers show combined flags across all "
        "five business indicators, not necessarily "
        "anomalies in the selected metric alone."
    )

    st.subheader("Statistical deviation")

    z_column = f"{metric}_zscore"

    fig = px.line(
        data,
        x="week",
        y=z_column,
        markers=True,
        title=(
            "Rolling Z-score: "
            + feature_labels[metric]
        )
    )

    threshold = metadata["zscore_threshold"]

    for value in [threshold, -threshold]:

        fig.add_hline(
            y=value,
            line_dash="dash",
            line_color="#F87171",
            annotation_text=f"Threshold {value}"
        )

    fig.update_yaxes(title="Standard deviations")

    show_chart(fig, "ml_anomaly_zscore")

    comparison = pd.DataFrame({
        "method": [
            "Rolling Z-score",
            "Isolation Forest",
            "Combined"
        ],
        "all_weeks": [
            metadata["total_statistical_anomalies"],
            metadata["total_isolation_anomalies"],
            metadata["total_combined_anomalies"]
        ],
        "holdout": [
            metadata["holdout_statistical_anomalies"],
            metadata["holdout_isolation_anomalies"],
            metadata["holdout_combined_anomalies"]
        ]
    })

    fig = px.bar(
        comparison,
        x="method",
        y=["all_weeks", "holdout"],
        barmode="group",
        title="Anomaly detection method comparison",
        labels={
            "value": "Flagged weeks",
            "method": "Detection method",
            "variable": "Period"
        }
    )

    show_chart(fig, "ml_anomaly_methods")

    st.info(
        "Anomaly flags identify investigation "
        "opportunities, not confirmed business "
        "failures or fraud. No ground truth "
        "anomaly labels are available."
    )

    st.subheader("Flagged weeks")

    if flags.empty:

        st.info("No flagged weeks in this period.")

    else:

        display_table(
            flags[[
                "week",
                "delivered_gmv",
                "total_orders",
                "late_delivery_rate_pct",
                "investigation_priority",
                "anomaly_indicators"
            ]],
            "ml_anomaly_flags_export"
        )

    with st.expander("Anomaly detection limitations"):
        for limitation in metadata["limitations"]:
            st.write("- " + limitation)


def delivery_risk():

    metadata = read_metadata(
        "delivery_model_metadata.json"
    )

    metrics = metadata["test_metrics"]
    baseline = metadata["baseline_metrics"]

    predictions = read_csv(
        "delivery_test_predictions.csv"
    )

    comparison = read_csv(
        "delivery_model_comparison.csv"
    )

    roc = read_csv(
        "delivery_roc_curve.csv"
    )

    pr = read_csv(
        "delivery_pr_curve.csv"
    )

    st.subheader("Delivery risk classification")

    metric_row([
        {
            "label": "Selected model",
            "value": readable(
                metadata["selected_model"]
            )
        },
        {
            "label": "Test orders",
            "value": number(
                metadata["test_records"]
            )
        },
        {
            "label": "ROC-AUC",
            "value": decimal(
                metrics["roc_auc"]
            )
        },
        {
            "label": "Average precision",
            "value": decimal(
                metrics["average_precision"]
            )
        }
    ])

    metric_row([
        {
            "label": "Precision",
            "value": percent(
                metrics["precision"]
            )
        },
        {
            "label": "Recall",
            "value": percent(
                metrics["recall"]
            )
        },
        {
            "label": "F1-score",
            "value": decimal(
                metrics["f1"]
            )
        },
        {
            "label": "Balanced accuracy",
            "value": percent(
                metrics["balanced_accuracy"]
            )
        }
    ])

    st.warning(
        "Experimental model: low precision "
        "and substantial false-positive alerts. "
        "Do not use for automated operational "
        "decisions without further validation."
    )

    matrix = [
        [
            metrics["true_negative"],
            metrics["false_positive"]
        ],
        [
            metrics["false_negative"],
            metrics["true_positive"]
        ]
    ]

    left, right = st.columns(2)

    with left:

        fig = px.imshow(
            matrix,
            x=[
                "Predicted on time",
                "Predicted late"
            ],
            y=[
                "Actual on time",
                "Actual late"
            ],
            text_auto=True,
            color_continuous_scale="Blues",
            title="Test confusion matrix",
            labels={
                "color": "Orders"
            }
        )

        show_chart(
            fig,
            "ml_delivery_confusion",
            400
        )

    with right:

        compare_metrics = pd.DataFrame({
            "metric": [
                "Accuracy",
                "Balanced accuracy",
                "Precision",
                "Recall",
                "F1-score"
            ],
            "selected_model": [
                metrics["accuracy"],
                metrics["balanced_accuracy"],
                metrics["precision"],
                metrics["recall"],
                metrics["f1"]
            ],
            "baseline": [
                baseline["accuracy"],
                baseline["balanced_accuracy"],
                baseline["precision"],
                baseline["recall"],
                baseline["f1"]
            ]
        })

        fig = px.bar(
            compare_metrics,
            x="metric",
            y=[
                "selected_model",
                "baseline"
            ],
            barmode="group",
            title="Model versus always-on-time baseline"
        )

        fig.update_yaxes(
            range=[0, 1.05],
            tickformat=".0%"
        )

        show_chart(
            fig,
            "ml_delivery_baseline",
            400
        )

    left, right = st.columns(2)

    with left:

        fig = px.area(
            roc,
            x="false_positive_rate",
            y="true_positive_rate",
            title=(
                "ROC curve | AUC "
                f"{metrics['roc_auc']:.3f}"
            ),
            labels={
                "false_positive_rate":
                    "False positive rate",
                "true_positive_rate":
                    "True positive rate"
            }
        )

        fig.add_shape(
            type="line",
            x0=0,
            y0=0,
            x1=1,
            y1=1,
            line=dict(
                dash="dash",
                color="#94A3B8"
            )
        )

        show_chart(fig, "ml_delivery_roc")

    with right:

        fig = px.line(
            pr,
            x="recall",
            y="precision",
            title=(
                "Precision-recall curve | AP "
                f"{metrics['average_precision']:.3f}"
            )
        )

        fig.add_hline(
            y=metadata["test_late_class_rate"],
            line_dash="dash",
            line_color="#94A3B8",
            annotation_text="Class prevalence"
        )

        fig.update_xaxes(range=[0, 1])
        fig.update_yaxes(range=[0, 1.05])

        show_chart(fig, "ml_delivery_pr")

    st.subheader("Risk score distribution")

    predictions["actual_outcome"] = (
        predictions["actual_late"].map({
            0: "On time",
            1: "Late"
        })
    )

    public = os.getenv("COMMERCEIQ_PUBLIC") == "1"
    if public:
        histogram = predictions.groupby(["risk_score", "actual_outcome"], as_index=False)["observation_count"].sum()
        fig = px.bar(histogram, x="risk_score", y="observation_count",
                     color="actual_outcome", barmode="overlay", opacity=0.65,
                     title="Historical holdout risk scores (35 bins)")
    else:
        fig = px.histogram(
            predictions,
            x="risk_score",
            color="actual_outcome",
            nbins=35,
            barmode="overlay",
            opacity=0.65,
            title="Historical holdout risk scores"
        )

    fig.add_vline(
        x=metadata["classification_threshold"],
        line_dash="dash",
        line_color="#FBBF24",
        annotation_text="Selected threshold"
    )

    show_chart(fig, "ml_delivery_scores", 400)

    st.caption(
        "Risk scores are not calibrated "
        "probabilities. The threshold was "
        "selected on validation data."
    )

    if metadata["feature_importance_available"]:

        importance = read_csv(
            "delivery_feature_importance.csv"
        )

        importance["feature_label"] = (
            importance["feature"].map(readable)
        )

        fig = px.bar(
            importance.sort_values(
                "importance_mean"
            ),
            x="importance_mean",
            y="feature_label",
            orientation="h",
            error_x="importance_std",
            color="importance_mean",
            color_continuous_scale="RdBu",
            title="Permutation feature importance",
            labels={
                "importance_mean":
                    "Average precision change",
                "feature_label": "Feature"
            }
        )

        show_chart(
            fig,
            "ml_delivery_importance",
            500
        )

        st.caption(
            "Negative importance can result from "
            "noise or feature interactions. "
            "These results are approximate "
            "and do not establish causation."
        )

    st.subheader("Historical risk exploration")

    states = sorted(
        predictions["customer_state"]
        .dropna()
        .unique()
        .tolist()
    )

    selection = st.multiselect(
        "Customer states within holdout dataset",
        states,
        key="ml_risk_states"
    )

    flagged_only = st.checkbox(
        "Show flagged orders only",
        value=True,
        key="ml_risk_flagged"
    )

    subset = predictions.copy()

    if selection:

        subset = subset[
            subset["customer_state"].isin(selection)
        ]

    if flagged_only:

        subset = subset[
            subset["predicted_late"] == 1
        ]

    metric_row([
        {
            "label": "Matching orders",
            "value": number(int(subset["observation_count"].sum()) if public else len(subset))
        },
        {
            "label": "Actual late orders",
            "value": number(
                (subset["actual_late"] * subset["observation_count"]).sum() if public else subset["actual_late"].sum()
            )
        },
        {
            "label": "Flagged orders",
            "value": number(
                (subset["predicted_late"] * subset["observation_count"]).sum() if public else subset["predicted_late"].sum()
            )
        }
    ])

    if subset.empty:

        st.info("No matching historical orders.")

    else:

        if public:
            weighted = subset.assign(
                orders=subset["observation_count"],
                actual_late_orders=subset["actual_late"] * subset["observation_count"],
                flagged_orders=subset["predicted_late"] * subset["observation_count"])
            state_summary = weighted.groupby("customer_state", as_index=False)[
                ["orders", "actual_late_orders", "flagged_orders", "score_sum"]].sum()
            state_summary["mean_risk_score"] = state_summary.pop("score_sum") / state_summary["orders"]
        else:
            state_summary = (
                subset.groupby(
                    "customer_state",
                    as_index=False
                )
                .agg(
                    orders=("actual_late", "size"),
                    actual_late_orders=(
                        "actual_late", "sum"
                    ),
                    flagged_orders=(
                        "predicted_late", "sum"
                    ),
                    mean_risk_score=(
                        "risk_score", "mean"
                    )
                )
            )

        display_table(
            state_summary,
            "ml_delivery_state_export"
        )

        if public:
            st.caption("Individual order observations are not distributed in the public version. Aggregate state data can be downloaded.")
        else:
            preview = subset.sort_values(
                "risk_score",
                ascending=False
            ).drop(
                columns=["order_id"],
                errors="ignore"
            )

            with st.expander(
                "Highest-risk historical observations"
            ):

                st.dataframe(
                    preview.head(100),
                    width="stretch",
                    hide_index=True
                )

                st.download_button(
                    "Download matching observations",
                    data=preview.to_csv(
                        index=False
                    ).encode("utf-8"),
                    file_name="commerceiq_risk_observations.csv",
                    mime="text/csv",
                    key="ml_risk_observation_export"
                )

    with st.expander("Validation model comparison"):
        display_table(
            comparison,
            "ml_delivery_comparison_export"
        )

    with st.expander("Model limitations"):
        for limitation in metadata["limitations"]:
            st.write("- " + limitation)


def render(filters):

    page_header(
        "Predictive Analytics",
        "Forecasting, anomaly detection and delivery risk"
    )

    st.info(
        "This page displays versioned historical "
        "machine learning experiments. Global "
        "sidebar filters do not retrain models "
        "or change their evaluation datasets."
    )

    if st.button(
        "Refresh model reports",
        key="ml_refresh"
    ):

        read_csv.clear()
        read_metadata.clear()
        st.rerun()

    required = [
        "forecast_metadata.json",
        "forecast_historical_data.csv",
        "sales_forecast.csv",
        "forecast_test_predictions.csv",
        "forecast_model_comparison.csv",
        "anomaly_metadata.json",
        "weekly_anomaly_results.csv",
        "delivery_model_metadata.json",
        "delivery_test_predictions.csv",
        "delivery_model_comparison.csv",
        "delivery_roc_curve.csv",
        "delivery_pr_curve.csv"
    ]

    missing = [
        filename
        for filename in required
        if not (REPORTS / filename).is_file()
    ]

    if missing:

        st.error(
            "Missing machine learning reports."
        )

        st.code("\n".join(missing))

        return

    tabs = st.tabs([
        "Sales Forecasting",
        "Anomaly Detection",
        "Delivery Risk Prediction"
    ])

    with tabs[0]:
        forecasting()

    with tabs[1]:
        anomalies()

    with tabs[2]:
        delivery_risk()

    st.divider()

    st.caption(
        "CommerceIQ predictive models are trained "
        "on historical Olist data. Model outputs "
        "require human interpretation and "
        "independent operational validation."
    )
