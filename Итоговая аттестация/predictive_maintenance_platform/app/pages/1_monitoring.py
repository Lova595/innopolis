from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from app.utils import METRICS_DIR, load_test_predictions, read_json, risk_category


st.title("📋 Мониторинг оборудования")
st.caption("Ретроспективная демонстрация на тестовом временном периоде")
st.info(
    "Это исторические прогнозы из holdout-выборки. Они показывают устройство "
    "интерфейса, но не являются текущим состоянием оборудования."
)

predictions = load_test_predictions()
metrics = read_json(METRICS_DIR / "selected_model_test_metrics.json") or {}
if predictions is None:
    st.error(
        "Не найден `artifacts/metrics/test_predictions.parquet`. "
        "Выполните ноутбук 02_model_experiments.ipynb."
    )
    st.stop()

threshold = float(metrics.get("threshold", 0.5))
predictions["Уровень риска"] = risk_category(
    predictions["failure_probability"], threshold
)
predictions["Риск, %"] = 100 * predictions["failure_probability"]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Наблюдений", f"{len(predictions):,}")
col2.metric("Машин", predictions["machine_id"].nunique())
col3.metric("Высокий риск", int((predictions["Уровень риска"] == "Высокий").sum()))
col4.metric("Порог модели", f"{threshold:.3f}")

st.subheader("Распределение уровней риска")
risk_counts = (
    predictions["Уровень риска"]
    .value_counts()
    .reindex(["Высокий", "Средний", "Низкий"], fill_value=0)
)
st.bar_chart(risk_counts)

minimum_risk = st.slider("Минимальный риск, %", 0.0, 100.0, 50.0, 1.0)
only_alerts = st.checkbox("Только предупреждения модели", value=False)
filtered = predictions[predictions["Риск, %"] >= minimum_risk].copy()
if only_alerts:
    filtered = filtered[filtered["alert"] == 1]
filtered = filtered.sort_values("failure_probability", ascending=False)

st.subheader("Приоритетный список для проверки инженером")
visible_columns = [
    "machine_id", "prediction_time", "Риск, %", "Уровень риска", "alert"
]
st.dataframe(
    filtered[visible_columns].head(200),
    use_container_width=True,
    hide_index=True,
    column_config={
        "Риск, %": st.column_config.ProgressColumn(
            min_value=0,
            max_value=100,
            format="%.2f",
        )
    },
)

st.download_button(
    "Скачать отфильтрованный список CSV",
    filtered[visible_columns].to_csv(index=False).encode("utf-8-sig"),
    file_name="historical_risk_ranking.csv",
    mime="text/csv",
)
