# Каталог данных

## Источники PostgreSQL

| Объект | Ключ | Содержание |
|---|---|---|
| `sensor_readings` | `sensor_id`, `recorded_at` | Значения датчиков |
| `sensors` | `sensor_id` | Привязка датчика к машине и типу |
| `sensor_types` | `sensor_type_id` | Тип, единица и допустимый диапазон |
| `machines` | `machine_id` | Оборудование и линия |
| `machine_events` | идентификатор события | Поломки и обслуживание |

## Производные наборы

| Объект | Владелец | Обновление | Контроль |
|---|---|---|---|
| `mv_sensor_telemetry_minute` | Data Engineering | Batch | Уникальность машина–минута |
| `mv_failure_target_hourly` | ML | Batch | Уникальность машина–час, баланс таргета |
| `mv_predictive_maintenance_gold` | ML | Batch | Схема, пропуски, отсутствие leakage |
| `predictive_maintenance_gold.parquet` | ML | После refresh Gold | SHA-256 и metadata JSON |
| `predictive_maintenance_sequences_60m.npz` | ML | После refresh Silver | Форма `(N, 60, 4)` и временная граница |

## Критические поля Gold

- идентификаторы: `machine_id`, `prediction_time`;
- контекст: `machine_type_code`, `line_id`, календарные признаки;
- универсальные сенсоры: температура и мощность;
- частичные сенсоры: вибрация, RPM, давление, влажность;
- качество данных: coverage и индикаторы доступности;
- таргет: `failure_next_6h`;
- только оценка: `next_breakdown_at`, `hours_to_failure`.

## Физические слои хранения

| Слой | Файл | Объём / количество строк |
|---|---|---|
| Bronze | `data/bronze/manufacturing.tar` | Около 130 МиБ |
| Bronze | `data/bronze/sensor_interval_summary.csv` | Профилирование |
| Bronze | `data/bronze/sensor_type_summary.csv` | Профилирование |
| Silver | `data/silver/minute_telemetry.parquet` | 614 085 × 28 |
| Silver | `data/silver/failure_target_hourly.parquet` | 17 082 × 6 |
| Silver | `data/silver/silver.metadata.json` | Метаданные и SHA-256 |
| Gold | `data/gold/predictive_maintenance_gold.parquet` | 17 082 наблюдения |
| Gold | `data/gold/predictive_maintenance_sequences_60m.npz` | Временные последовательности |

## Проверки целостности

- 96 единиц оборудования.
- 269 положительных часовых наблюдений (1,5748%).
- Уникальность составных ключей Silver.
- Отсутствие пропусков в ключах Silver.
- Совпадение SHA-256 файлов с метаданными.
- Согласованность Silver и Gold по шести общим столбцам.

## Классификация данных

Подготовленные ML-наборы предназначены для анализа оборудования.
Исходная база содержит дополнительные предметные таблицы,
в том числе employees и customers.

Исходная база содержит синтетические учебные данные.
Данные разрешены к передаче в рамках итоговой аттестации.

Пароли PostgreSQL и локальные настройки не включаются в Git
и итоговый архив.

Большие наборы данных и модели хранятся как локальные артефакты
или во внешнем хранилище и включаются в ZIP итоговой аттестации.
