from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import streamlit as st

from app.utils import METRICS_DIR, read_json


st.title("📈 Качество и ограничения модели")

metrics = read_json(METRICS_DIR / "selected_model_test_metrics.json")
if metrics:
    test = metrics.get("test_metrics", {})
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("ROC-AUC", f"{test.get('ROC_AUC', float('nan')):.4f}")
    col2.metric("PR-AUC", f"{test.get('PR_AUC', float('nan')):.4f}")
    col3.metric("Recall", f"{test.get('Recall', float('nan')):.2%}")
    col4.metric("Precision", f"{test.get('Precision', float('nan')):.2%}")

sequence_path = METRICS_DIR / "sequence_model_comparison.csv"
if sequence_path.exists():
    st.subheader("Эксперимент с последовательностями")
    sequence = pd.read_csv(sequence_path)
    st.dataframe(sequence, use_container_width=True, hide_index=True)

walk_path = METRICS_DIR / "walk_forward_stability_summary.csv"
if walk_path.exists():
    st.subheader("Walk-forward устойчивость")
    walk = pd.read_csv(walk_path)
    st.dataframe(walk, use_container_width=True, hide_index=True)

st.subheader("Критерии допуска")
gates = pd.DataFrame(
    [
        ["PR-AUC выше базовой частоты минимум в 2 раза", "Не пройден"],
        ["Стабильное качество на будущих периодах", "Не пройден"],
        ["Приемлемая нагрузка ложными предупреждениями", "Не пройден"],
        ["Автоматическая остановка оборудования", "Запрещена"],
        ["Shadow mode и ручная проверка инженером", "Разрешены"],
    ],
    columns=["Критерий", "Статус"],
)
st.dataframe(gates, use_container_width=True, hide_index=True)
st.error(
    "Модель не прошла производственные критерии. 1D CNN показала на тесте "
    "ROC-AUC 0,4406 и PR-AUC 0,0116 и отклонена."
)
