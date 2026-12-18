from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from app.utils import METRICS_DIR


st.title("💰 Экономика предупреждений")
st.caption("Сценарный анализ, не фактический финансовый эффект")

path = METRICS_DIR / "economic_scenario_summary.csv"
if not path.exists():
    st.error("Не найден `economic_scenario_summary.csv`. Выполните ноутбук 05_business_threshold.ipynb.")
    st.stop()

economics = pd.read_csv(path)
costs = sorted(economics["Стоимость поломки"].unique().tolist())
selected_cost = st.select_slider("Сценарная стоимость поломки, ₽", options=costs, value=500_000 if 500_000 in costs else costs[0])
feature_sets = sorted(economics["Набор признаков"].unique().tolist())
selected_features = st.multiselect("Наборы признаков", feature_sets, default=feature_sets)

filtered = economics[
    (economics["Стоимость поломки"] == selected_cost)
    & (economics["Набор признаков"].isin(selected_features))
].copy()
filtered = filtered.sort_values("Общая_экономия", ascending=False)

best = filtered.iloc[0]
col1, col2, col3, col4 = st.columns(4)
col1.metric("Лучшая расчётная экономия", f"{best['Общая_экономия']:,.0f} ₽")
col2.metric("Event recall", f"{best['Event recall']:.1%}")
col3.metric("Ложных / 100 машино-дней", f"{best['Ложных на 100 машино-дней']:.1f}")
col4.metric("Положительных фолдов", f"{int(best['Положительных_фолдов'])}/4")

chart = filtered.pivot_table(
    index="Бюджет предупреждений",
    columns=["Набор признаков", "Cooldown, ч"],
    values="Общая_экономия",
)
# Streamlit передаёт имена серий обратно в pandas при построении графика.
# Кортежи MultiIndex в некоторых версиях Streamlit интерпретируются как
# единый составной ключ и приводят к KeyError, поэтому делаем имена плоскими.
chart.columns = [
    f"{feature_set} · cooldown {int(cooldown)} ч"
    for feature_set, cooldown in chart.columns.to_flat_index()
]
chart = chart.sort_index()
st.line_chart(chart)

st.subheader("Конфигурации")
visible = [
    "Набор признаков", "Бюджет предупреждений", "Cooldown, ч", "Event recall",
    "Операционная precision", "Ложных на 100 машино-дней", "Общая_экономия",
    "Экономия, %", "Безубыточная стоимость поломки", "Положительных_фолдов",
]
st.dataframe(filtered[visible], use_container_width=True, hide_index=True)

st.warning(
    "Перед пилотом необходимо заменить сценарные стоимости реальными данными "
    "предприятия и установить допустимое число проверок в день."
)
