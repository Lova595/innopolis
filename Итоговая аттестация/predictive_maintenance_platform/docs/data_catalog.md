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

## Классификация данных

Датасет не содержит персональных данных. Пароли PostgreSQL и локальные пути
относятся к конфигурации и не должны попадать в Git. Полные выгрузки и модели
хранятся как локальные артефакты или во внешнем хранилище.
