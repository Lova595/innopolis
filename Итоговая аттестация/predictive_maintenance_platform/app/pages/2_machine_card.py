from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from app.utils import load_gold, load_test_predictions


st.title("🔧 Карточка оборудования")
st.caption("Телеметрия и риск на историческом тестовом периоде")

predictions = load_test_predictions()
gold_columns = [
    "machine_id", "machine_code", "machine_type_code", "line_id", "prediction_time",
    "temperature_avg_1h", "power_avg_1h", "vibration_avg_1h", "rpm_avg_1h",
    "failure_next_6h", "next_breakdown_at", "hours_to_failure",
]
gold = load_gold(gold_columns)
if predictions is None or gold is None:
    st.error("Не найдены Gold-данные или сохранённые тестовые прогнозы.")
    st.stop()

data = gold.merge(
    predictions[["machine_id", "prediction_time", "failure_probability", "alert"]],
    on=["machine_id", "prediction_time"],
    how="inner",
)
machine_ids = sorted(data["machine_id"].unique().tolist())
if not machine_ids:
    st.warning("В пересечении Gold-слоя и прогнозов нет наблюдений.")
    st.stop()

machine_id = st.selectbox("Машина", machine_ids)
machine = data[data["machine_id"] == machine_id].sort_values("prediction_time").copy()
first = machine.iloc[0]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Код", first.get("machine_code", machine_id))
col2.metric("Тип", first.get("machine_type_code", "—"))
col3.metric("Линия", first.get("line_id", "—"))
col4.metric("Максимальный риск", f"{100 * machine['failure_probability'].max():.1f}%")

st.subheader("Риск поломки")
risk_chart = machine.set_index("prediction_time")[["failure_probability"]].rename(
    columns={"failure_probability": "Вероятность поломки"}
)
st.line_chart(risk_chart)

st.subheader("Температура и мощность")
sensor_chart = machine.set_index("prediction_time")[["temperature_avg_1h", "power_avg_1h"]].rename(
    columns={"temperature_avg_1h": "Температура", "power_avg_1h": "Мощность"}
)
st.line_chart(sensor_chart)

with st.expander("Дополнительные каналы"):
    st.line_chart(
        machine.set_index("prediction_time")[["vibration_avg_1h", "rpm_avg_1h"]]
    )

st.subheader("Моменты повышенного риска")
events = machine[(machine["alert"] == 1) | (machine["failure_next_6h"] == 1)].copy()
events["Риск, %"] = 100 * events["failure_probability"]
st.dataframe(
    events[["prediction_time", "Риск, %", "alert", "failure_next_6h", "hours_to_failure"]],
    use_container_width=True,
    hide_index=True,
)

st.warning("Рекомендация носит информационный характер и требует проверки инженером.")
