# Predictive Maintenance Platform

Учебный end-to-end проект по теме №22 «Машиностроительная промышленность».
Платформа подготавливает телеметрию, оценивает риск поломки оборудования в
следующие 6 часов, сравнивает модели во времени и предоставляет MVP на базе
FastAPI и Streamlit.

> **Статус: исследовательский MVP в shadow mode.** Система не останавливает
> оборудование и не создаёт обязательные заявки. Все рекомендации должен
> подтвердить инженер.

## Бизнес-задача

Целевая переменная `failure_next_6h`:

- `0` — поломка в следующие 6 часов не ожидается;
- `1` — произойдёт событие `BREAKDOWN`.

Практический результат — рейтинг машин для дополнительной проверки. Из-за
редкого целевого класса и нестабильности качества на будущем периоде
автоматическая остановка оборудования запрещена.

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
| Часовая Logistic Regression | 0,5331 | 0,0176 | Исследовательский baseline |
| Sequence Logistic Regression | 0,5746 | 0,0173 | Слабый сигнал |
| 1D CNN | 0,4406 | 0,0116 | Отклонена |

1D CNN показала лучший результат на validation, но не обобщилась на будущий
тестовый период. В готовом сервисе используется сохранённая Logistic
Regression. Подробности приведены в [model card](docs/model_card.md).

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

Дополнительная документация:
[архитектура](docs/architecture.md),
[каталог данных](docs/data_catalog.md),
[runbook](docs/runbook.md).

## Структура проекта

```text
predictive_maintenance_platform/
├── app/                 # Streamlit
├── services/api/        # FastAPI
├── src/                 # data, models, evaluation, monitoring
├── sql/                 # Source -> Silver -> Target -> Gold
├── notebooks/           # исследования 01–07
├── scripts/             # воспроизводимые экспорты и MLflow-логирование
├── docs/                # архитектура, model card, runbook
├── tests/               # API и доменные проверки
├── docker/              # контейнеры API, UI, MLflow
├── data/                # подготовленные данные
└── artifacts/           # модели, метрики и результаты экспериментов
```

## Быстрый запуск через Docker

Это основной и рекомендуемый способ проверки приложения на любой операционной
системе.

Требования:

- Linux — Docker Engine и плагин Docker Compose;
- Windows или macOS — Docker Desktop;
- свободные локальные порты `5000`, `8000` и `8501`.

Распакуйте архив и перейдите в каталог `predictive_maintenance_platform`, где
расположен файл `docker-compose.yml`. На Windows рекомендуется использовать
короткий путь без кириллицы, например
`C:\projects\predictive_maintenance_platform`.

Создайте рабочий файл `.env`.

Linux и macOS:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Windows CMD:

```cmd
copy .env.example .env
```

Запустите сервисы. Команда одинакова для всех операционных систем:

```bash
docker compose up --build
```

После запуска откройте:

- Streamlit — <http://localhost:8501>
- FastAPI / OpenAPI — <http://localhost:8000/docs>
- health check — <http://localhost:8000/health>
- MLflow — <http://localhost:5000>

Для остановки нажмите `Ctrl+C`, затем выполните на любой ОС:

```bash
docker compose down
```

> Для запуска готового приложения достаточно основного файла
> `requirements.txt`: Docker-образы FastAPI и Streamlit устанавливают
> зависимости именно из него. PyTorch для работы сервиса не требуется.

## Проверка и запуск без Docker

Проект рассчитан на Python 3.11. Локальное имя Conda-окружения не требуется.

### Linux и macOS

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
pytest -q
```

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
pytest -q
```

Если PowerShell запрещает активацию виртуального окружения, разрешите запуск
локальных скриптов для текущего пользователя и повторите активацию:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### Windows CMD

```cmd
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
copy .env.example .env
pytest -q
```

Ожидаемый результат проверки: `9 passed`.

После установки зависимостей запустите API из корня проекта:

```bash
uvicorn services.api.main:app --reload --host 0.0.0.0 --port 8000
```

В отдельном терминале активируйте то же виртуальное окружение командой для
вашей ОС и запустите Streamlit:

```bash
streamlit run app/streamlit_app.py
```

## Зависимости 1D CNN

`requirements-cnn.txt` содержит PyTorch и нужен только для повторного запуска
эксперимента с 1D CNN из `notebooks/07_sequence_model.ipynb`. Сначала
установите основные зависимости, затем дополнительные:

```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-cnn.txt
```

Для запуска приложения, API и обычных тестов устанавливать
`requirements-cnn.txt` **не нужно**. Объединять два файла зависимостей также не
нужно.

## Регистрация экспериментов в MLflow

После запуска Docker Compose сохранённые метрики и модели можно перенести из
`artifacts` в MLflow. Команда выполняется из корня проекта в локальном
окружении, где установлен `requirements.txt`.

Универсальная команда для Linux, macOS и Windows:

```bash
python scripts/log_existing_experiments.py
```

В Linux и macOS также доступна сокращённая команда через `make`:

```bash
make log-mlflow
```

Скрипт создаёт эксперимент `predictive-maintenance`, регистрирует часовые
модели и сравнение Sequence Logistic Regression с 1D CNN. Повторный запуск не
дублирует уже зарегистрированные результаты.

MLflow принимает артефакты через HTTP (`--serve-artifacts`), поэтому локальному
процессу не требуется доступ к внутреннему пути контейнера.

## Типовые проблемы запуска

- **Docker daemon недоступен** — запустите Docker Engine или Docker Desktop.
- **Порт уже занят** — остановите процесс, использующий порт `5000`, `8000` или
  `8501`, и повторите запуск.
- **Не найден `.env`** — скопируйте `.env.example` командой для своей ОС.
- **MLflow открылся без экспериментов** — при запущенных контейнерах выполните
  `python scripts/log_existing_experiments.py`.
- **PowerShell блокирует `Activate.ps1`** — примените команду
  `Set-ExecutionPolicy` из раздела локального запуска.
- **Docker испытывает проблемы с путём на Windows** — переместите проект в
  короткий каталог без кириллицы и пробелов.

## Подготовка данных

Для повторного экспорта наборов после создания материализованных представлений:

```bash
python scripts/export_gold_dataset.py
python scripts/export_sequence_dataset.py
```

Подготовленные данные, модели и метрики, необходимые для проверки готового MVP,
уже включены в архив итоговой аттестации.

## Пример API-запроса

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

Отсутствующие признаки отмечаются в `missing_features`; итоговое решение
остаётся за инженером. Для штатного пакетного инференса следует передавать
полный Gold-набор признаков.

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
