/*
05. Контроль качества Gold-слоя перед экспортом.

Запросы ничего не изменяют. Во всех проверках invalid_* ожидается значение 0,
а запрос дубликатов должен вернуть пустой результат.
*/

-- 1. Общая структурная проверка.
SELECT
    COUNT(*) AS rows_count,
    COUNT(DISTINCT (machine_id, prediction_time)) AS unique_keys_count,
    COUNT(DISTINCT machine_id) AS machines_count,
    COUNT(*) FILTER (
        WHERE failure_next_6h NOT IN (0, 1)
           OR failure_next_6h IS NULL
    ) AS invalid_target_count,
    COUNT(*) FILTER (
        WHERE telemetry_minutes_1h < 1
           OR telemetry_minutes_1h > 60
    ) AS invalid_hour_coverage_count
FROM public.mv_predictive_maintenance_gold;

-- 2. Проверка согласованности таргета и времени до поломки.
SELECT
    COUNT(*) FILTER (
        WHERE failure_next_6h = 1
          AND next_breakdown_at IS NULL
    ) AS positive_without_breakdown_time,
    COUNT(*) FILTER (
        WHERE failure_next_6h = 0
          AND next_breakdown_at IS NOT NULL
    ) AS negative_with_breakdown_time,
    COUNT(*) FILTER (
        WHERE failure_next_6h = 1
          AND (hours_to_failure <= 0 OR hours_to_failure > 6)
    ) AS invalid_hours_to_failure,
    COUNT(*) FILTER (
        WHERE next_breakdown_at IS NOT NULL
          AND next_breakdown_at <= prediction_time
    ) AS breakdown_not_after_prediction
FROM public.mv_predictive_maintenance_gold;

-- 3. Проверка долей покрытия сенсорных каналов.
SELECT
    COUNT(*) FILTER (
        WHERE temperature_coverage_1h NOT BETWEEN 0 AND 1
    ) AS invalid_temperature_coverage,
    COUNT(*) FILTER (
        WHERE power_coverage_1h NOT BETWEEN 0 AND 1
    ) AS invalid_power_coverage,
    COUNT(*) FILTER (
        WHERE vibration_coverage_1h NOT BETWEEN 0 AND 1
    ) AS invalid_vibration_coverage,
    COUNT(*) FILTER (
        WHERE rpm_coverage_1h NOT BETWEEN 0 AND 1
    ) AS invalid_rpm_coverage,
    COUNT(*) FILTER (
        WHERE pressure_coverage_1h NOT BETWEEN 0 AND 1
    ) AS invalid_pressure_coverage,
    COUNT(*) FILTER (
        WHERE humidity_coverage_1h NOT BETWEEN 0 AND 1
    ) AS invalid_humidity_coverage
FROM public.mv_predictive_maintenance_gold;

-- 4. Проверка дублей. Результат должен быть пустым.
SELECT
    machine_id,
    prediction_time,
    COUNT(*) AS duplicates_count
FROM public.mv_predictive_maintenance_gold
GROUP BY machine_id, prediction_time
HAVING COUNT(*) > 1;

-- 5. Контроль временного порядка внутри каждой машины.
WITH ordered AS (
    SELECT
        machine_id,
        prediction_time,
        LAG(prediction_time) OVER (
            PARTITION BY machine_id
            ORDER BY prediction_time
        ) AS previous_prediction_time
    FROM public.mv_predictive_maintenance_gold
)
SELECT COUNT(*) AS invalid_time_order_count
FROM ordered
WHERE previous_prediction_time >= prediction_time;
