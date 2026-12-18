/*
01. Профилирование плотности телеметрии.

Назначение:
- оценить число показаний и машин для каждого типа сенсора;
- сравнить настроенный и фактический интервал измерений;
- определить временной диапазон и крупные разрывы.

Скрипт ничего не изменяет в базе данных.
*/

-- 1. Объем и временной диапазон показаний.
SELECT
    st.type_code AS sensor_type,
    st.measurement_unit,
    COUNT(DISTINCT s.sensor_id) AS sensors_count,
    COUNT(DISTINCT s.machine_id) AS machines_count,
    COUNT(sr.reading_id) AS readings_count,
    MIN(sr.recorded_at) AS first_reading_at,
    MAX(sr.recorded_at) AS last_reading_at,
    ROUND(AVG(s.sampling_interval_seconds)::numeric, 2) AS configured_interval_seconds,
    COUNT(*) FILTER (
        WHERE sr.numeric_value < st.min_valid_value
           OR sr.numeric_value > st.max_valid_value
    ) AS outside_valid_range_count
FROM public.sensor_readings AS sr
JOIN public.sensors AS s
    ON s.sensor_id = sr.sensor_id
JOIN public.sensor_types AS st
    ON st.sensor_type_id = s.sensor_type_id
GROUP BY st.type_code, st.measurement_unit
ORDER BY st.type_code;

-- 2. Фактические интервалы между соседними измерениями одного сенсора.
WITH ordered_readings AS (
    SELECT
        s.sensor_id,
        s.machine_id,
        st.type_code AS sensor_type,
        sr.recorded_at,
        EXTRACT(
            EPOCH FROM sr.recorded_at
            - LAG(sr.recorded_at) OVER (
                PARTITION BY s.sensor_id
                ORDER BY sr.recorded_at
            )
        ) AS gap_seconds
    FROM public.sensor_readings AS sr
    JOIN public.sensors AS s
        ON s.sensor_id = sr.sensor_id
    JOIN public.sensor_types AS st
        ON st.sensor_type_id = s.sensor_type_id
)
SELECT
    sensor_type,
    COUNT(*) FILTER (WHERE gap_seconds IS NOT NULL) AS intervals_count,
    ROUND(AVG(gap_seconds) FILTER (WHERE gap_seconds > 0)::numeric, 2) AS average_gap_seconds,
    ROUND(
        (
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY gap_seconds)
            FILTER (WHERE gap_seconds > 0)
        )::numeric,
        2
    ) AS median_gap_seconds,
    ROUND(
        (
            PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY gap_seconds)
            FILTER (WHERE gap_seconds > 0)
        )::numeric,
        2
    ) AS p90_gap_seconds,
    COUNT(*) FILTER (WHERE gap_seconds > 300) AS gaps_over_5_minutes,
    COUNT(*) FILTER (WHERE gap_seconds > 3600) AS gaps_over_1_hour
FROM ordered_readings
GROUP BY sensor_type
ORDER BY sensor_type;

-- 3. Количество показаний по дням: используется для проверки пропусков и сезонности.
SELECT
    DATE_TRUNC('day', sr.recorded_at) AS reading_day,
    st.type_code AS sensor_type,
    COUNT(*) AS readings_count,
    COUNT(DISTINCT s.machine_id) AS machines_count
FROM public.sensor_readings AS sr
JOIN public.sensors AS s
    ON s.sensor_id = sr.sensor_id
JOIN public.sensor_types AS st
    ON st.sensor_type_id = s.sensor_type_id
GROUP BY DATE_TRUNC('day', sr.recorded_at), st.type_code
ORDER BY reading_day, sensor_type;
