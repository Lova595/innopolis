/*
03. Часовые моменты прогнозирования и целевая переменная failure_next_6h.

Правила:
- prediction_time — конец часа, за который доступна телеметрия;
- failure_next_6h = 1, если BREAKDOWN начинается строго после prediction_time
  и не позднее prediction_time + 6 часов;
- последние 6 часов для каждой машины исключаются: для них будущий таргет
  нельзя считать полностью наблюдаемым;
- первый час после уже произошедшей поломки исключается, чтобы модель не
  обучалась на состоянии после аварии;
- признаки здесь не рассчитываются, поэтому данные из будущего в X не попадают.

При разделении выборки позднее дополнительно используется временной purge 6 часов.
*/

DROP MATERIALIZED VIEW IF EXISTS public.mv_failure_target_hourly;

CREATE MATERIALIZED VIEW public.mv_failure_target_hourly AS
WITH hourly_prediction_points AS (
    SELECT
        machine_id,
        DATE_TRUNC('hour', reading_minute) + INTERVAL '1 hour'
            AS prediction_time,
        COUNT(*) AS telemetry_minutes_1h
    FROM public.mv_sensor_telemetry_minute
    GROUP BY
        machine_id,
        DATE_TRUNC('hour', reading_minute) + INTERVAL '1 hour'
),
machine_observation_end AS (
    SELECT
        machine_id,
        MAX(reading_minute) AS last_observed_at
    FROM public.mv_sensor_telemetry_minute
    GROUP BY machine_id
),
eligible_prediction_points AS (
    SELECT
        p.machine_id,
        p.prediction_time,
        p.telemetry_minutes_1h,
        coverage.last_observed_at
    FROM hourly_prediction_points AS p
    JOIN machine_observation_end AS coverage
        ON coverage.machine_id = p.machine_id
    WHERE p.prediction_time + INTERVAL '6 hours'
          <= coverage.last_observed_at
      AND NOT EXISTS (
          SELECT 1
          FROM public.machine_events AS recent_event
          JOIN public.machine_event_types AS recent_type
              ON recent_type.event_type_id = recent_event.event_type_id
          WHERE recent_event.machine_id = p.machine_id
            AND recent_type.event_code = 'BREAKDOWN'
            AND recent_event.started_at > p.prediction_time - INTERVAL '1 hour'
            AND recent_event.started_at <= p.prediction_time
      )
)
SELECT
    p.machine_id,
    p.prediction_time,
    p.telemetry_minutes_1h,
    next_failure.next_breakdown_at,
    CASE
        WHEN next_failure.next_breakdown_at IS NOT NULL THEN 1
        ELSE 0
    END::smallint AS failure_next_6h,
    CASE
        WHEN next_failure.next_breakdown_at IS NOT NULL
        THEN ROUND(
            (
                EXTRACT(
                    EPOCH FROM next_failure.next_breakdown_at - p.prediction_time
                ) / 3600.0
            )::numeric,
            3
        )
        ELSE NULL
    END AS hours_to_failure
FROM eligible_prediction_points AS p
LEFT JOIN LATERAL (
    SELECT MIN(me.started_at) AS next_breakdown_at
    FROM public.machine_events AS me
    JOIN public.machine_event_types AS met
        ON met.event_type_id = me.event_type_id
    WHERE me.machine_id = p.machine_id
      AND met.event_code = 'BREAKDOWN'
      AND me.started_at > p.prediction_time
      AND me.started_at <= p.prediction_time + INTERVAL '6 hours'
) AS next_failure ON TRUE
WITH DATA;

CREATE UNIQUE INDEX ux_mv_failure_target_hourly_machine_time
    ON public.mv_failure_target_hourly (machine_id, prediction_time);

CREATE INDEX ix_mv_failure_target_hourly_time
    ON public.mv_failure_target_hourly (prediction_time);

CREATE INDEX ix_mv_failure_target_hourly_target
    ON public.mv_failure_target_hourly (failure_next_6h);

COMMENT ON MATERIALIZED VIEW public.mv_failure_target_hourly IS
'Часовые моменты прогноза и таргет BREAKDOWN в следующие 6 часов; без первого часа после поломки.';

-- 1. Размер, период и баланс классов.
SELECT
    COUNT(*) AS samples_count,
    COUNT(DISTINCT machine_id) AS machines_count,
    MIN(prediction_time) AS first_prediction_time,
    MAX(prediction_time) AS last_prediction_time,
    SUM(failure_next_6h) AS positive_samples,
    COUNT(*) - SUM(failure_next_6h) AS negative_samples,
    ROUND(
        100.0 * SUM(failure_next_6h) / NULLIF(COUNT(*), 0),
        4
    ) AS positive_percent
FROM public.mv_failure_target_hourly;

-- 2. Проверка уникальности ключа. Результат должен быть пустым.
SELECT
    machine_id,
    prediction_time,
    COUNT(*) AS duplicates_count
FROM public.mv_failure_target_hourly
GROUP BY machine_id, prediction_time
HAVING COUNT(*) > 1;

-- 3. Число отдельных поломок, для которых сформировано хотя бы одно
-- положительное часовое окно.
SELECT
    COUNT(DISTINCT (machine_id, next_breakdown_at)) AS covered_breakdowns,
    COUNT(DISTINCT machine_id) FILTER (
        WHERE failure_next_6h = 1
    ) AS machines_with_positive_samples,
    MIN(hours_to_failure) AS minimum_lead_time_hours,
    MAX(hours_to_failure) AS maximum_lead_time_hours
FROM public.mv_failure_target_hourly
WHERE failure_next_6h = 1;

-- 4. Распределение количества доступных минут в часовом окне.
SELECT
    MIN(telemetry_minutes_1h) AS minimum_minutes,
    ROUND(AVG(telemetry_minutes_1h)::numeric, 2) AS average_minutes,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY telemetry_minutes_1h
    ) AS median_minutes,
    PERCENTILE_CONT(0.9) WITHIN GROUP (
        ORDER BY telemetry_minutes_1h
    ) AS p90_minutes,
    MAX(telemetry_minutes_1h) AS maximum_minutes,
    COUNT(*) FILTER (
        WHERE telemetry_minutes_1h >= 30
    ) AS samples_with_at_least_30_minutes
FROM public.mv_failure_target_hourly;

-- 5. Пример положительных наблюдений.
SELECT *
FROM public.mv_failure_target_hourly
WHERE failure_next_6h = 1
ORDER BY prediction_time, machine_id
LIMIT 20;
