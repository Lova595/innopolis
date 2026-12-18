# Runbook локального MVP

## 1. Подготовка

```bash
conda activate ds_school21
cp .env.example .env
python -m pip install -r requirements.txt
```

Проверьте, что PostgreSQL запущен и `.env` содержит корректный пароль.

## 2. Воспроизводимый порядок данных

Последовательно выполните SQL-файлы `01`–`05`, затем:

```bash
python scripts/export_gold_dataset.py
python scripts/export_sequence_dataset.py
```

## 3. Артефакт модели

После выполнения `02_model_experiments.ipynb` должен существовать файл:

```text
artifacts/models/best_model.joblib
```

## 4. Локальный запуск

Терминал 1:

```bash
uvicorn services.api.main:app --reload --port 8000
```

Терминал 2:

```bash
streamlit run app/streamlit_app.py
```

Откройте:

- API: <http://localhost:8000/docs>
- Streamlit: <http://localhost:8501>

## 5. Docker Compose

```bash
docker compose up --build
```

Дополнительно будет доступен MLflow: <http://localhost:5000>.

## 6. Проверки

```bash
pytest -q
curl http://localhost:8000/health
curl http://localhost:8000/model-info
```

## 7. Действия при предупреждении

1. Проверить свежесть и полноту телеметрии.
2. Сопоставить риск с историей машины.
3. Передать рекомендацию инженеру.
4. Зафиксировать решение и фактический результат.
5. Не останавливать оборудование автоматически.

## 8. Частые проблемы

- `503 Файл модели не найден`: выполните ноутбук 02 или исправьте `MODEL_PATH`.
- пустые страницы Streamlit: выполните исследовательские ноутбуки, создающие метрики.
- ошибка PostgreSQL: проверьте сервис, порт и переменные `DB_*`.
- CUDA недоступна: CNN может работать на CPU; на serving она не используется.
