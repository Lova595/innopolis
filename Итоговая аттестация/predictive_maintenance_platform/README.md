# Predictive Maintenance Platform

Учебный проект по теме №22 «Машиностроительная промышленность».
Платформа подготавливает телеметрию, оценивает риск поломки оборудования в
следующие 6 часов, сравнивает модели во времени и предоставляет MVP на базе
FastAPI и Streamlit.

> **Статус: исследовательский MVP.** Система не останавливает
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
[runbook](docs/runbook.md),
[руководство пользователя](docs/user_guide.md).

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

## Подготовка данных и воспроизводимость

Проект предоставляется в двух версиях:

- **Минимальная версия** (`predictive_maintenance_submission_minimal.zip`)
  содержит код, ноутбуки, подготовленные Gold-датасеты, модели,
  метрики, результаты профилирования Bronze и документацию.
  Предназначена для запуска приложения и повторения ML-экспериментов.
- **Полная версия** (`predictive_maintenance_submission_full.zip`)
  дополнительно содержит исходную базу PostgreSQL и файлы Silver.
  Предназначена для полного воспроизведения ETL.

Полная версия предоставляется по ссылке в комментарии
к итоговой аттестации.

Ниже приведён состав данных полной версии.

### Состав данных

| Слой | Файл | Назначение |
|---|---|---|
| Bronze | `manufacturing.tar` | Исходная база PostgreSQL |
| Bronze | `sensor_interval_summary.csv` | Профилирование интервалов телеметрии |
| Bronze | `sensor_type_summary.csv` | Профилирование типов датчиков |
| Silver | `minute_telemetry.parquet` | Минутная телеметрия: 614 085 строк, 28 столбцов |
| Silver | `failure_target_hourly.parquet` | Часовой таргет: 17 082 строки, 6 столбцов |
| Silver | `silver.metadata.json` | Метаданные и SHA-256 |
| Gold | `predictive_maintenance_gold.parquet` | Часовые признаки для ML |
| Gold | `predictive_maintenance_gold.csv` | CSV-версия набора признаков |
| Gold | `predictive_maintenance_sequences_60m.npz` | Последовательности для 1D CNN |
| Gold | `predictive_maintenance_sequences_60m.parquet` | Метаданные последовательностей |
| Gold | `*.metadata.json` | Метаданные подготовленных наборов |

Общий объём данных до упаковки составляет около 201 МиБ.

### Контроль качества данных

- Оборудование: 96 машин.
- Минутная телеметрия: 614 085 наблюдений.
- Часовые наблюдения: 17 082.
- Положительный класс: 269 наблюдений (1,5748%).
- Дубли и пропуски в ключах Silver отсутствуют.
- Контрольные суммы файлов Silver проверены.
- Исходная резервная копия совпадает с оригиналом по SHA-256.
- Silver и Gold согласованы по идентификаторам, времени,
  покрытию телеметрии, таргету и времени следующей поломки.

### Вариант 1. Работа с подготовленными данными

Для запуска готового MVP восстановление PostgreSQL не требуется.

Подготовленные данные Gold, модели, метрики и промежуточные
артефакты уже включены в архив. Ноутбуки 01–07 используют
локальные подготовленные наборы данных.

### Вариант 2. Полное воспроизведение ETL

Для этого варианта необходимо использовать полную версию архива.

Этот вариант предназначен для повторного формирования данных
из исходной базы.

Требования:

- PostgreSQL 16;
- утилиты `createdb`, `pg_restore`, `psql`;
- Python 3.11 и зависимости из `requirements.txt`.

Исходная резервная копия создана PostgreSQL 16.3
в формате TAR.

Создайте отдельную пустую базу данных:

```bash
createdb -h localhost -U postgres manufacturing_review
```

Восстановите исходные данные:

```bash
pg_restore -h localhost -U postgres --no-owner --no-privileges --exit-on-error -d manufacturing_review data/bronze/manufacturing.tar
```

При необходимости укажите своего пользователя PostgreSQL.
Не выполняйте восстановление поверх существующей рабочей базы.

Настройте локальный `.env` на созданную базу:
`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`.
Для данного примера `DB_NAME=manufacturing_review`.

Выполните SQL-скрипты последовательно:

```bash
psql -h localhost -U postgres -d manufacturing_review -v ON_ERROR_STOP=1 -f sql/01_profile_sensor_density.sql
psql -h localhost -U postgres -d manufacturing_review -v ON_ERROR_STOP=1 -f sql/02_create_minute_telemetry.sql
psql -h localhost -U postgres -d manufacturing_review -v ON_ERROR_STOP=1 -f sql/03_create_failure_target.sql
psql -h localhost -U postgres -d manufacturing_review -v ON_ERROR_STOP=1 -f sql/04_create_gold_features.sql
psql -h localhost -U postgres -d manufacturing_review -v ON_ERROR_STOP=1 -f sql/05_check_data_quality.sql
```

Экспортируйте подготовленные наборы:

```bash
python scripts/export_silver_dataset.py
python scripts/export_gold_dataset.py
python scripts/export_sequence_dataset.py
```

Повторный экспорт перезаписывает локальные файлы данных.
Для воспроизведения рекомендуется использовать отдельную копию проекта.

SQL-скрипт `06_export_training_dataset.sql` содержит SQL-часть
экспорта обучающего набора; основной локальный экспорт
выполняется Python-скриптом.

### Хранение и распространение

Большие наборы данных и исходная резервная копия исключены
из обычных Git-коммитов. Они включаются в полную версию ZIP
итоговой аттестации.

Bronze и Silver исключены из контекста сборки Docker,
поскольку готовому сервису эти данные не требуются.

Исходная база содержит синтетические учебные данные.
Данные разрешены к передаче в рамках итоговой аттестации.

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

### Возможный конфликт сетей Docker

По умолчанию используется подсеть `10.250.0.0/24`.

Если Docker сообщает об ошибке `Pool overlaps with other one`
или `all predefined address pools have been fully subnetted`,
проверьте существующие сети Docker и сетевые маршруты:

```bash
docker network ls
ip -4 route
```

При необходимости укажите свободную подсеть в файле `.env`,
например:

```env
DOCKER_SUBNET=10.251.0.0/24
```

Указанная подсеть является примером и должна быть свободна
в окружении пользователя. Изменение системных настроек Docker
не требуется.
