/*
04. Gold-слой: признаки модели предиктивного обслуживания.

Для каждой строки mv_failure_target_hourly рассчитываются только признаки,
которые были известны строго до prediction_time:
- статистики телеметрии за 1, 3 и 6 часов;
- тренды и изменения относительно предыдущего часа;
- полнота сенсорных каналов;
- история поломок и завершенного обслуживания;
- характеристики оборудования и календарные признаки.

next_breakdown_at и hours_to_failure сохраняются только для анализа качества.
Их запрещено передавать модели как объясняющие признаки.
*/

DROP MATERIALIZED VIEW IF EXISTS public.mv_predictive_maintenance_gold;

CREATE MATERIALIZED VIEW public.mv_predictive_maintenance_gold AS
SELECT
    target.machine_id,
    target.prediction_time,
    machine.machine_code,
    machine_type.type_code AS machine_type_code,
    machine.line_id,
    machine_type.nominal_power_kw,
    ROUND(
        EXTRACT(EPOCH FROM target.prediction_time - machine.commissioned_at)
        / 86400.0,
        2
    ) AS machine_age_days,
    EXTRACT(HOUR FROM target.prediction_time)::smallint AS hour_of_day,
    EXTRACT(ISODOW FROM target.prediction_time)::smallint AS day_of_week,

    target.telemetry_minutes_1h,
    telemetry.observed_minutes_3h,
    telemetry.observed_minutes_6h,

    telemetry.temperature_avg_1h,
    telemetry.temperature_min_1h,
    telemetry.temperature_max_1h,
    telemetry.temperature_std_1h,
    telemetry.temperature_avg_3h,
    telemetry.temperature_std_3h,
    telemetry.temperature_avg_6h,
    telemetry.temperature_std_6h,
    telemetry.temperature_trend_1h,
    telemetry.temperature_delta_vs_previous_1h,
    telemetry.temperature_out_of_range_minutes_1h,
    telemetry.temperature_out_of_range_share_1h,
    telemetry.temperature_out_of_range_share_6h,

    telemetry.power_avg_1h,
    telemetry.power_min_1h,
    telemetry.power_max_1h,
    telemetry.power_std_1h,
    telemetry.power_avg_3h,
    telemetry.power_std_3h,
    telemetry.power_avg_6h,
    telemetry.power_std_6h,
    telemetry.power_trend_1h,
    telemetry.power_delta_vs_previous_1h,

    telemetry.vibration_avg_1h,
    telemetry.vibration_max_1h,
    telemetry.vibration_std_1h,
    telemetry.vibration_avg_3h,
    telemetry.vibration_avg_6h,
    telemetry.vibration_trend_1h,

    telemetry.rpm_avg_1h,
    telemetry.rpm_min_1h,
    telemetry.rpm_max_1h,
    telemetry.rpm_std_1h,
    telemetry.rpm_avg_3h,
    telemetry.rpm_avg_6h,
    telemetry.rpm_trend_1h,

    telemetry.pressure_avg_1h,
    telemetry.pressure_avg_6h,
    telemetry.humidity_avg_1h,
    telemetry.humidity_avg_6h,

    telemetry.temperature_coverage_1h,
    telemetry.power_coverage_1h,
    telemetry.vibration_coverage_1h,
    telemetry.rpm_coverage_1h,
    telemetry.pressure_coverage_1h,
    telemetry.humidity_coverage_1h,

    CASE WHEN telemetry.vibration_points_6h > 0 THEN 1 ELSE 0 END::smallint
        AS has_vibration_6h,
    CASE WHEN telemetry.rpm_points_6h > 0 THEN 1 ELSE 0 END::smallint
        AS has_rpm_6h,
    CASE WHEN telemetry.pressure_points_6h > 0 THEN 1 ELSE 0 END::smallint
        AS has_pressure_6h,
    CASE WHEN telemetry.humidity_points_6h > 0 THEN 1 ELSE 0 END::smallint
        AS has_humidity_6h,

    COALESCE(maintenance.maintenance_count_30d, 0) AS maintenance_count_30d,
    COALESCE(maintenance.maintenance_downtime_30d, 0) AS maintenance_downtime_30d,
    maintenance.hours_since_last_maintenance,

    COALESCE(history.breakdown_count_30d, 0) AS previous_breakdown_count_30d,
    history.hours_since_last_breakdown,

    target.next_breakdown_at,
    target.hours_to_failure,
    target.failure_next_6h
FROM public.mv_failure_target_hourly AS target
JOIN public.machines AS machine
    ON machine.machine_id = target.machine_id
JOIN public.machine_types AS machine_type
    ON machine_type.machine_type_id = machine.machine_type_id
LEFT JOIN LATERAL (
    SELECT
        COUNT(*) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '3 hours'
        ) AS observed_minutes_3h,
        COUNT(*) AS observed_minutes_6h,

        AVG(minute_data.temperature_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS temperature_avg_1h,
        MIN(minute_data.temperature_min) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS temperature_min_1h,
        MAX(minute_data.temperature_max) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS temperature_max_1h,
        STDDEV_SAMP(minute_data.temperature_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS temperature_std_1h,
        AVG(minute_data.temperature_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '3 hours'
        ) AS temperature_avg_3h,
        STDDEV_SAMP(minute_data.temperature_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '3 hours'
        ) AS temperature_std_3h,
        AVG(minute_data.temperature_avg) AS temperature_avg_6h,
        STDDEV_SAMP(minute_data.temperature_avg) AS temperature_std_6h,
        REGR_SLOPE(
            minute_data.temperature_avg::double precision,
            EXTRACT(EPOCH FROM minute_data.reading_minute)::double precision
        ) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) * 3600.0 AS temperature_trend_1h,
        AVG(minute_data.temperature_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        )
        - AVG(minute_data.temperature_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '2 hours'
              AND minute_data.reading_minute < target.prediction_time - INTERVAL '1 hour'
        ) AS temperature_delta_vs_previous_1h,
        COUNT(*) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
              AND minute_data.temperature_out_of_range_count > 0
        ) AS temperature_out_of_range_minutes_1h,
        AVG(
            CASE
                WHEN minute_data.temperature_out_of_range_count > 0 THEN 1.0
                ELSE 0.0
            END
        ) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
              AND minute_data.temperature_avg IS NOT NULL
        ) AS temperature_out_of_range_share_1h,
        AVG(
            CASE
                WHEN minute_data.temperature_out_of_range_count > 0 THEN 1.0
                ELSE 0.0
            END
        ) FILTER (
            WHERE minute_data.temperature_avg IS NOT NULL
        ) AS temperature_out_of_range_share_6h,

        AVG(minute_data.power_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS power_avg_1h,
        MIN(minute_data.power_min) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS power_min_1h,
        MAX(minute_data.power_max) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS power_max_1h,
        STDDEV_SAMP(minute_data.power_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS power_std_1h,
        AVG(minute_data.power_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '3 hours'
        ) AS power_avg_3h,
        STDDEV_SAMP(minute_data.power_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '3 hours'
        ) AS power_std_3h,
        AVG(minute_data.power_avg) AS power_avg_6h,
        STDDEV_SAMP(minute_data.power_avg) AS power_std_6h,
        REGR_SLOPE(
            minute_data.power_avg::double precision,
            EXTRACT(EPOCH FROM minute_data.reading_minute)::double precision
        ) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) * 3600.0 AS power_trend_1h,
        AVG(minute_data.power_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        )
        - AVG(minute_data.power_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '2 hours'
              AND minute_data.reading_minute < target.prediction_time - INTERVAL '1 hour'
        ) AS power_delta_vs_previous_1h,

        AVG(minute_data.vibration_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS vibration_avg_1h,
        MAX(minute_data.vibration_max) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS vibration_max_1h,
        STDDEV_SAMP(minute_data.vibration_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS vibration_std_1h,
        AVG(minute_data.vibration_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '3 hours'
        ) AS vibration_avg_3h,
        AVG(minute_data.vibration_avg) AS vibration_avg_6h,
        REGR_SLOPE(
            minute_data.vibration_avg::double precision,
            EXTRACT(EPOCH FROM minute_data.reading_minute)::double precision
        ) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) * 3600.0 AS vibration_trend_1h,

        AVG(minute_data.rpm_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS rpm_avg_1h,
        MIN(minute_data.rpm_min) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS rpm_min_1h,
        MAX(minute_data.rpm_max) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS rpm_max_1h,
        STDDEV_SAMP(minute_data.rpm_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS rpm_std_1h,
        AVG(minute_data.rpm_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '3 hours'
        ) AS rpm_avg_3h,
        AVG(minute_data.rpm_avg) AS rpm_avg_6h,
        REGR_SLOPE(
            minute_data.rpm_avg::double precision,
            EXTRACT(EPOCH FROM minute_data.reading_minute)::double precision
        ) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) * 3600.0 AS rpm_trend_1h,

        AVG(minute_data.pressure_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS pressure_avg_1h,
        AVG(minute_data.pressure_avg) AS pressure_avg_6h,
        AVG(minute_data.humidity_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        ) AS humidity_avg_1h,
        AVG(minute_data.humidity_avg) AS humidity_avg_6h,

        COUNT(minute_data.temperature_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        )::double precision
        / NULLIF(target.telemetry_minutes_1h, 0) AS temperature_coverage_1h,
        COUNT(minute_data.power_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        )::double precision
        / NULLIF(target.telemetry_minutes_1h, 0) AS power_coverage_1h,
        COUNT(minute_data.vibration_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        )::double precision
        / NULLIF(target.telemetry_minutes_1h, 0) AS vibration_coverage_1h,
        COUNT(minute_data.rpm_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        )::double precision
        / NULLIF(target.telemetry_minutes_1h, 0) AS rpm_coverage_1h,
        COUNT(minute_data.pressure_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        )::double precision
        / NULLIF(target.telemetry_minutes_1h, 0) AS pressure_coverage_1h,
        COUNT(minute_data.humidity_avg) FILTER (
            WHERE minute_data.reading_minute >= target.prediction_time - INTERVAL '1 hour'
        )::double precision
        / NULLIF(target.telemetry_minutes_1h, 0) AS humidity_coverage_1h,

        COUNT(minute_data.vibration_avg) AS vibration_points_6h,
        COUNT(minute_data.rpm_avg) AS rpm_points_6h,
        COUNT(minute_data.pressure_avg) AS pressure_points_6h,
        COUNT(minute_data.humidity_avg) AS humidity_points_6h
    FROM public.mv_sensor_telemetry_minute AS minute_data
    WHERE minute_data.machine_id = target.machine_id
      AND minute_data.reading_minute >= target.prediction_time - INTERVAL '6 hours'
      AND minute_data.reading_minute < target.prediction_time
) AS telemetry ON TRUE
LEFT JOIN LATERAL (
    SELECT
        COUNT(*) FILTER (
            WHERE work_order.completed_at >= target.prediction_time - INTERVAL '30 days'
        ) AS maintenance_count_30d,
        SUM(work_order.downtime_minutes) FILTER (
            WHERE work_order.completed_at >= target.prediction_time - INTERVAL '30 days'
        ) AS maintenance_downtime_30d,
        EXTRACT(
            EPOCH FROM target.prediction_time - MAX(work_order.completed_at)
        ) / 3600.0 AS hours_since_last_maintenance
    FROM public.maintenance_work_orders AS work_order
    WHERE work_order.machine_id = target.machine_id
      AND work_order.completed_at IS NOT NULL
      AND work_order.completed_at < target.prediction_time
) AS maintenance ON TRUE
LEFT JOIN LATERAL (
    SELECT
        COUNT(*) FILTER (
            WHERE event.started_at >= target.prediction_time - INTERVAL '30 days'
        ) AS breakdown_count_30d,
        EXTRACT(
            EPOCH FROM target.prediction_time - MAX(event.started_at)
        ) / 3600.0 AS hours_since_last_breakdown
    FROM public.machine_events AS event
    JOIN public.machine_event_types AS event_type
        ON event_type.event_type_id = event.event_type_id
    WHERE event.machine_id = target.machine_id
      AND event_type.event_code = 'BREAKDOWN'
      AND event.started_at < target.prediction_time
) AS history ON TRUE
WITH DATA;

CREATE UNIQUE INDEX ux_mv_predictive_maintenance_gold_machine_time
    ON public.mv_predictive_maintenance_gold (machine_id, prediction_time);

CREATE INDEX ix_mv_predictive_maintenance_gold_time
    ON public.mv_predictive_maintenance_gold (prediction_time);

CREATE INDEX ix_mv_predictive_maintenance_gold_target
    ON public.mv_predictive_maintenance_gold (failure_next_6h);

COMMENT ON MATERIALIZED VIEW public.mv_predictive_maintenance_gold IS
'Gold-слой: часовые признаки из прошлого и таргет поломки в следующие 6 часов.';

-- 1. Контроль размера и баланса: должен совпасть с таргет-витриной.
SELECT
    COUNT(*) AS rows_count,
    COUNT(DISTINCT machine_id) AS machines_count,
    MIN(prediction_time) AS first_prediction_time,
    MAX(prediction_time) AS last_prediction_time,
    SUM(failure_next_6h) AS positive_samples,
    ROUND(
        100.0 * SUM(failure_next_6h) / NULLIF(COUNT(*), 0),
        4
    ) AS positive_percent
FROM public.mv_predictive_maintenance_gold;

-- 2. Проверка уникальности ключа. Результат должен быть пустым.
SELECT
    machine_id,
    prediction_time,
    COUNT(*) AS duplicates_count
FROM public.mv_predictive_maintenance_gold
GROUP BY machine_id, prediction_time
HAVING COUNT(*) > 1;

-- 3. Полнота основных групп признаков.
SELECT
    COUNT(*) AS rows_count,
    COUNT(*) FILTER (WHERE temperature_avg_1h IS NULL) AS missing_temperature_1h,
    COUNT(*) FILTER (WHERE power_avg_1h IS NULL) AS missing_power_1h,
    COUNT(*) FILTER (WHERE vibration_avg_1h IS NULL) AS missing_vibration_1h,
    COUNT(*) FILTER (WHERE rpm_avg_1h IS NULL) AS missing_rpm_1h,
    COUNT(*) FILTER (WHERE hours_since_last_maintenance IS NULL)
        AS missing_maintenance_history,
    COUNT(*) FILTER (WHERE hours_since_last_breakdown IS NULL)
        AS missing_breakdown_history
FROM public.mv_predictive_maintenance_gold;

-- 4. Сравнение баланса таргета по полноте текущего часа.
SELECT
    CASE
        WHEN telemetry_minutes_1h >= 30 THEN '30-60 минут'
        ELSE 'менее 30 минут'
    END AS coverage_group,
    COUNT(*) AS samples_count,
    SUM(failure_next_6h) AS positive_samples,
    ROUND(
        100.0 * SUM(failure_next_6h) / NULLIF(COUNT(*), 0),
        4
    ) AS positive_percent
FROM public.mv_predictive_maintenance_gold
GROUP BY coverage_group
ORDER BY coverage_group;

-- 5. Пример строк. next_breakdown_at и hours_to_failure не являются фичами.
SELECT *
FROM public.mv_predictive_maintenance_gold
ORDER BY prediction_time, machine_id
LIMIT 20;
