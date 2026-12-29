"""Only allowlisted runtime artifacts may be transferred from the private database."""
from pathlib import Path

ARTIFACTS = (
    "ai/ai_schema_catalog.json",
    "ml/forecast_metadata.json", "ml/forecast_historical_data.csv",
    "ml/sales_forecast.csv", "ml/forecast_test_predictions.csv",
    "ml/forecast_model_comparison.csv", "ml/anomaly_metadata.json",
    "ml/weekly_anomaly_results.csv", "ml/delivery_model_metadata.json",
    "ml/delivery_test_predictions.csv", "ml/delivery_model_comparison.csv",
    "ml/delivery_roc_curve.csv", "ml/delivery_pr_curve.csv",
    "ml/delivery_feature_importance.csv",
)
MAX_ARTIFACT_BYTES = 8 * 1024 * 1024

def restore_artifacts(connection, root):
    with connection.cursor() as cur:
        cur.execute("SELECT name, content FROM cloud_runtime.artifacts")
        rows = dict(cur.fetchall())
    if set(rows) != set(ARTIFACTS):
        raise RuntimeError("Cloud runtime artifact set is incomplete.")
    for name in ARTIFACTS:
        content = bytes(rows[name])
        if not content or len(content) > MAX_ARTIFACT_BYTES:
            raise RuntimeError("Invalid runtime artifact size.")
        dest = Path(root) / "reports" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".tmp")
        tmp.write_bytes(content)
        tmp.replace(dest)
