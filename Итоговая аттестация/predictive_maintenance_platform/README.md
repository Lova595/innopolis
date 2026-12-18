# Predictive Maintenance Platform

Учебный end-to-end проект по теме №22 «Машиностроительная промышленность».
Платформа готовит телеметрию, обучает модели риска поломки в следующие 6 часов,
сравнивает их во времени и предоставляет FastAPI/Streamlit MVP.

> **Статус: исследовательский MVP в shadow mode.** Модель не управляет
> оборудованием и не заменяет решение инженера.

## Бизнес-задача

Целевая переменная `failure_next_6h`:

- `0` — поломка в следующие 6 часов не ожидается;
- `1` — произойдёт событие `BREAKDOWN`.

Практический результат — рейтинг машин для дополнительной проверки. Из-за
редкого класса и нестабильности на будущем периоде автоматическая остановка
запрещена.

## Что реализовано

- PostgreSQL-профилирование и проверка плотности датчиков;
- Silver-слой минутной телеметрии;
- Gold-слой часовых признаков и таргета;
- хронологические выборки с purge-интервалами;
- Logistic Regression, CatBoost и Dummy baseline;
- подбор порога и event-level метрики;
- walk-forward валидация и PSI;
- экономические сценарии и cooldown предупреждений;
- 60-минутные последовательности и эксперимент 1D CNN;
- MLflow-трекинг;
- FastAPI inference service;
- Streamlit-интерфейс инженера;
- Docker Compose и Pytest.

## Итог моделирования

| Эксперимент | ROC-AUC test | PR-AUC test | Решение |
|---|---:|---:|---|
| Часовая Logistic Regression | 0,5331 | 0,0176 | Только исследовательский baseline |
| Sequence Logistic Regression | 0,5746 | 0,0173 | Слабый сигнал |
| 1D CNN | 0,4406 | 0,0116 | Отклонена |

1D CNN была лучше на validation, но не обобщилась на будущий тестовый период.
Подробности приведены в [model card](docs/model_card.md).

## Архитектура

```mermaid
flowchart LR
    A[PostgreSQL] --> B[Silver]
    B --> C[Gold]
    C --> D[ML + MLflow]
    D --> E[FastAPI]
    E --> F[Streamlit]
    C --> G[Качество и drift]
    G --> F
```

Подробности: [архитектура](docs/architecture.md),
[каталог данных](docs/data_catalog.md), [runbook](docs/runbook.md).

## Структура

```text
predictive_maintenance_platform/
├── app/                 # Streamlit
├── services/api/        # FastAPI
├── src/                 # data, models, evaluation, monitoring
├── sql/                 # Source -> Silver -> Target -> Gold
├── notebooks/           # исследования 01–07
├── scripts/             # воспроизводимые экспорты
├── docs/                # архитектура, model card, runbook
├── tests/               # API и доменные проверки
├── docker/              # контейнеры API, UI, MLflow
├── data/                # локальные данные, исключены из Git
└── artifacts/           # модели и метрики, исключены из Git
```

## Локальный запуск

```bash
conda activate ds_school21
cp .env.example .env
python -m pip install -r requirements.txt
pytest -q
```

API:

```bash
uvicorn services.api.main:app --reload --port 8000
```

Streamlit в отдельном терминале:

```bash
streamlit run app/streamlit_app.py
```

Адреса:

- Streamlit: <http://localhost:8501>
- OpenAPI: <http://localhost:8000/docs>
- health check: <http://localhost:8000/health>

## Подготовка данных

После создания материализованных представлений:

```bash
python scripts/export_gold_dataset.py
python scripts/export_sequence_dataset.py
```

## Docker Compose

```bash
docker compose up --build
```

Сервисы:

- Streamlit — <http://localhost:8501>
- FastAPI — <http://localhost:8000>
- MLflow — <http://localhost:5000>

### Регистрация экспериментов в MLflow

После запуска Docker Compose перенесите сохранённые ноутбуками метрики и модели
из `artifacts` в MLflow:

```bash
make log-mlflow
```

Скрипт создаёт эксперимент `predictive-maintenance`, регистрирует часовые
модели и сравнение Sequence Logistic Regression с 1D CNN. Повторный запуск не
дублирует уже зарегистрированные результаты.

MLflow настроен на приём артефактов через HTTP (`--serve-artifacts`), поэтому
локальному процессу не требуется доступ к внутреннему пути контейнера.

## Пример API

```bash
curl -X POST http://localhost:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{
    "machine_id": 7,
    "prediction_time": "2025-06-01T10:00:00+11:00",
    "features": {
      "machine_type_code": "ROBOT",
      "line_id": 4,
      "hour_of_day": 10,
      "day_of_week": 7,
      "temperature_avg_1h": 87.5,
      "power_avg_1h": 2.4
    }
  }'
```

Отсутствующие признаки отмечаются в `missing_features`; решение остаётся за
инженером. Для штатного пакетного инференса следует передавать полный Gold-набор.

## Качество и безопасность

- таргет и будущие даты исключены из признаков;
- разделение выполнено по времени;
- API всегда возвращает признак `shadow_mode`;
- model card фиксирует ограничения;
- интерфейс помечает тестовые прогнозы как ретроспективные;
- производственный допуск не пройден.

## Автор

Любовь Шумилова — итоговая аттестация программы
«Инженер-архитектор в сфере искусственного интеллекта».
