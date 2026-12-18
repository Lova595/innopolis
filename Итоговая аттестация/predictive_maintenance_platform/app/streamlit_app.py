from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from app.utils import METRICS_DIR, api_get, read_json


st.set_page_config(
    page_title="Предиктивное обслуживание",
    page_icon="🛠️",
    layout="wide",
)

st.title("🛠️ Предиктивное обслуживание оборудования")
st.caption("Исследовательская система поддержки инженера — shadow mode")
st.warning(
    "Система не останавливает оборудование и не создаёт обязательные заявки. "
    "Все рекомендации должен подтвердить инженер."
)

health = api_get("health")
model_info = api_get("model-info")
metrics = read_json(METRICS_DIR / "selected_model_test_metrics.json")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Горизонт прогноза", "6 часов")
col2.metric("Режим", "Shadow")
col3.metric("API", "Доступен" if health else "Недоступен")
col4.metric(
    "Модель",
    "Загружена" if model_info and model_info.get("model_ready") else "Нет артефакта",
)

st.subheader("Назначение MVP")
st.write(
    "Платформа объединяет подготовку данных, эксперименты, API и аналитический "
    "интерфейс. Текущая модель используется для исследовательского ранжирования "
    "машин по риску, а не для автоматического управления производством."
)

if model_info:
    with st.expander("Информация о подключённой модели"):
        st.json(model_info)
else:
    st.info(
        "API не отвечает. Для локального запуска выполните: "
        "`uvicorn services.api.main:app --reload --port 8000`."
    )

if metrics:
    test_metrics = metrics.get("test_metrics", {})
    st.subheader("Последняя зафиксированная тестовая оценка")
    metric_columns = st.columns(4)
    metric_columns[0].metric("ROC-AUC", f"{test_metrics.get('ROC_AUC', float('nan')):.3f}")
    metric_columns[1].metric("PR-AUC", f"{test_metrics.get('PR_AUC', float('nan')):.3f}")
    metric_columns[2].metric("Recall", f"{test_metrics.get('Recall', float('nan')):.1%}")
    metric_columns[3].metric("Предупреждений", int(test_metrics.get("Alerts", 0)))

st.subheader("Разделы")
st.markdown(
    """
    - **Мониторинг** — ретроспективный рейтинг риска на тестовом периоде.
    - **Карточка оборудования** — телеметрия, риск и события выбранной машины.
    - **Качество модели** — сравнение моделей и критерии допуска.
    - **Экономика** — чувствительность результата к стоимости ошибок.
    """
)

st.caption(f"Каталог метрик: {Path(METRICS_DIR)}")
