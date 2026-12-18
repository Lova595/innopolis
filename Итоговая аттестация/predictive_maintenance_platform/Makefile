.PHONY: install test check api app mlflow log-mlflow compose down

install:
	python -m pip install -r requirements.txt

test:
	pytest -q

check:
	python -m compileall -q app services src scripts tests
	pytest -q

api:
	uvicorn services.api.main:app --reload --port 8000

app:
	streamlit run app/streamlit_app.py

mlflow:
	mlflow server --host 127.0.0.1 --port 5000 --backend-store-uri sqlite:///mlflow.db --default-artifact-root ./mlruns

log-mlflow:
	python scripts/log_existing_experiments.py

compose:
	docker compose up --build

down:
	docker compose down
