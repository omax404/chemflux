.PHONY: setup run test frontend package report clean

PY ?= python3

setup:            ## one-command install: python deps + frontend vendor + build
	$(PY) -m pip install -r requirements.txt
	$(MAKE) frontend

frontend:         ## rebuild the Vite frontend (requires node/npm)
	cd frontend && npm ci --no-audit --no-fund && npm run build

run:              ## run the app (serves the prebuilt frontend + API)
	$(PY) app.py

test:             ## CI script: run the whole pytest suite
	$(PY) -m pytest tests/ -v

report:           ## per-family reaction-engine metrics (held-out test set)
	$(PY) scripts/report_metrics.py

package:          ## build wheel + sdist into dist/
	$(PY) -m pip install build --quiet
	$(PY) -m build

clean:
	rm -rf .pytest_cache __pycache__ */__pycache__
