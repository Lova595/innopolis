/*
06. Экспорт обучающей выборки.

После создания Gold-слоя здесь будет запрос для воспроизводимой выгрузки CSV
или Parquet с фиксированным перечнем признаков и целевой переменной.
*/

SELECT *
FROM public.mv_predictive_maintenance_gold
ORDER BY prediction_time, machine_id;
