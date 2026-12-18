/*
02. Silver-слой: минутная телеметрия.

Основание для выбора гранулярности:
- медианный фактический интервал всех типов сенсоров составляет 56-64 секунды;
- p90 составляет 90-93 секунды;
- настроенный интервал не отражает фактическую частоту поступления данных.

Материализованное представление содержит одну строку на машину и минуту.
Длительные разрывы не заполняются искусственно: отсутствие показаний остается
явной информацией и позднее преобразуется в признаки качества/доступности.
*/

DROP MATERIALIZED VIEW IF EXISTS public.mv_sensor_telemetry_minute;

CREATE MATERIALIZED VIEW public.mv_sensor_telemetry_minute AS
SELECT
    s.machine_id,
    DATE_TRUNC('minute', sr.recorded_at) AS reading_minute,

    AVG(sr.numeric_value) FILTER (
        WHERE st.type_code = 'TEMPERATURE'
    ) AS temperature_avg,
    MIN(sr.numeric_value) FILTER (
        WHERE st.type_code = 'TEMPERATURE'
    ) AS temperature_min,
    MAX(sr.numeric_value) FILTER (
        WHERE st.type_code = 'TEMPERATURE'
    ) AS temperature_max,
    STDDEV_SAMP(sr.numeric_value) FILTER (
        WHERE st.type_code = 'TEMPERATURE'
    ) AS temperature_std,
    COUNT(*) FILTER (
        WHERE st.type_code = 'TEMPERATURE'
    ) AS temperature_readings_count,
    COUNT(*) FILTER (
        WHERE st.type_code = 'TEMPERATURE'
          AND (
              (st.min_valid_value IS NOT NULL AND sr.numeric_value < st.min_valid_value)
              OR
              (st.max_valid_value IS NOT NULL AND sr.numeric_value > st.max_valid_value)
          )
    ) AS temperature_out_of_range_count,

    AVG(sr.numeric_value) FILTER (
        WHERE st.type_code = 'POWER'
    ) AS power_avg,
    MIN(sr.numeric_value) FILTER (
        WHERE st.type_code = 'POWER'
    ) AS power_min,
    MAX(sr.numeric_value) FILTER (
        WHERE st.type_code = 'POWER'
    ) AS power_max,
    STDDEV_SAMP(sr.numeric_value) FILTER (
        WHERE st.type_code = 'POWER'
    ) AS power_std,
    COUNT(*) FILTER (
        WHERE st.type_code = 'POWER'
    ) AS power_readings_count,

    AVG(sr.numeric_value) FILTER (
        WHERE st.type_code = 'VIBRATION'
    ) AS vibration_avg,
    MIN(sr.numeric_value) FILTER (
        WHERE st.type_code = 'VIBRATION'
    ) AS vibration_min,
    MAX(sr.numeric_value) FILTER (
        WHERE st.type_code = 'VIBRATION'
    ) AS vibration_max,
    STDDEV_SAMP(sr.numeric_value) FILTER (
        WHERE st.type_code = 'VIBRATION'
    ) AS vibration_std,
    COUNT(*) FILTER (
        WHERE st.type_code = 'VIBRATION'
    ) AS vibration_readings_count,

    AVG(sr.numeric_value) FILTER (
        WHERE st.type_code = 'RPM'
    ) AS rpm_avg,
    MIN(sr.numeric_value) FILTER (
        WHERE st.type_code = 'RPM'
    ) AS rpm_min,
    MAX(sr.numeric_value) FILTER (
        WHERE st.type_code = 'RPM'
    ) AS rpm_max,
    STDDEV_SAMP(sr.numeric_value) FILTER (
        WHERE st.type_code = 'RPM'
    ) AS rpm_std,
    COUNT(*) FILTER (
        WHERE st.type_code = 'RPM'
    ) AS rpm_readings_count,

    AVG(sr.numeric_value) FILTER (
        WHERE st.type_code = 'PRESSURE'
    ) AS pressure_avg,
    COUNT(*) FILTER (
        WHERE st.type_code = 'PRESSURE'
    ) AS pressure_readings_count,

    AVG(sr.numeric_value) FILTER (
        WHERE st.type_code = 'HUMIDITY'
    ) AS humidity_avg,
    COUNT(*) FILTER (
        WHERE st.type_code = 'HUMIDITY'
    ) AS humidity_readings_count,

    COUNT(*) AS total_readings_count
FROM public.sensor_readings AS sr
JOIN public.sensors AS s
    ON s.sensor_id = sr.sensor_id
JOIN public.sensor_types AS st
    ON st.sensor_type_id = s.sensor_type_id
GROUP BY
    s.machine_id,
    DATE_TRUNC('minute', sr.recorded_at)
WITH DATA;

CREATE UNIQUE INDEX ux_mv_sensor_telemetry_minute_machine_time
    ON public.mv_sensor_telemetry_minute (machine_id, reading_minute);

CREATE INDEX ix_mv_sensor_telemetry_minute_time
    ON public.mv_sensor_telemetry_minute (reading_minute);

COMMENT ON MATERIALIZED VIEW public.mv_sensor_telemetry_minute IS
'Silver-слой: агрегированные показания сенсоров по машине и минуте без заполнения временных разрывов.';

-- 1. Размер и временной диапазон Silver-слоя.
SELECT
    COUNT(*) AS rows_count,
    COUNT(DISTINCT machine_id) AS machines_count,
    MIN(reading_minute) AS first_reading_minute,
    MAX(reading_minute) AS last_reading_minute,
    PG_SIZE_PRETTY(
        PG_TOTAL_RELATION_SIZE('public.mv_sensor_telemetry_minute')
    ) AS relation_size
FROM public.mv_sensor_telemetry_minute;

-- 2. Проверка уникальности ключа.
SELECT
    machine_id,
    reading_minute,
    COUNT(*) AS duplicates_count
FROM public.mv_sensor_telemetry_minute
GROUP BY machine_id, reading_minute
HAVING COUNT(*) > 1;

-- 3. Доступность каналов в минутных строках.
SELECT
    COUNT(*) AS rows_count,
    COUNT(*) FILTER (WHERE temperature_avg IS NOT NULL) AS rows_with_temperature,
    COUNT(*) FILTER (WHERE power_avg IS NOT NULL) AS rows_with_power,
    COUNT(*) FILTER (WHERE vibration_avg IS NOT NULL) AS rows_with_vibration,
    COUNT(*) FILTER (WHERE rpm_avg IS NOT NULL) AS rows_with_rpm,
    COUNT(*) FILTER (WHERE pressure_avg IS NOT NULL) AS rows_with_pressure,
    COUNT(*) FILTER (WHERE humidity_avg IS NOT NULL) AS rows_with_humidity,
    COUNT(*) FILTER (
        WHERE temperature_out_of_range_count > 0
    ) AS rows_with_temperature_out_of_range
FROM public.mv_sensor_telemetry_minute;

-- 4. Пример подготовленных строк.
SELECT *
FROM public.mv_sensor_telemetry_minute
ORDER BY machine_id, reading_minute
LIMIT 20;
