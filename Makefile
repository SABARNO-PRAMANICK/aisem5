SHELL := /bin/bash
ROOT := $(CURDIR)

# Local toolchain lives inside the project; nothing is installed system-wide.
export PATH := $(ROOT)/.tools/node/bin:$(ROOT)/.tools/uv:$(PATH)
export UV_PYTHON_INSTALL_DIR := $(ROOT)/.tools/python

UV := $(ROOT)/.tools/uv/uv
VENV := $(ROOT)/.venv
PY := $(VENV)/bin/python
PIP := $(UV) pip install --python $(PY)

.DEFAULT_GOAL := help

.PHONY: help venv install install-web setup check fetch ingest reingest query api web dev build-web test lint smoke eval eval-live record backup clean

help:
	@echo "PrivacyPal"
	@echo "  make setup        install Python + frontend dependencies"
	@echo "  make check        verify API key, plan, model, and index"
	@echo "  make fetch        download/verify knowledge-base sources"
	@echo "  make ingest       extract, chunk, embed and index documents"
	@echo "  make query Q=\"…\"  retrieval check without calling the LLM"
	@echo "  make dev          run API (:8000) and UI (:5173) together"
	@echo "  make api | web    run one service"
	@echo "  make test         unit tests"
	@echo "  make eval         run the evaluation set (no credits)"
	@echo "  make eval-live    evaluate with real generation"
	@echo "  make review       apply answer scores to the latest eval CSV"
	@echo "  make record       record answers for offline cache mode"
	@echo "  make smoke        end-to-end check"
	@echo "  make backup       snapshot the vector store and manifests"

$(VENV):
	$(UV) venv --python 3.12 $(VENV)

venv: $(VENV)

install: $(VENV)
	$(PIP) install -r requirements-dev.txt

install-web:
	cd frontend && npm install

setup: install install-web

check:
	$(PY) scripts/check_provider.py

fetch:
	$(PY) scripts/fetch_sources.py

ingest:
	$(PY) scripts/ingest.py --all

reingest:
	$(PY) scripts/ingest.py --all --rebuild

query:
	@test -n "$(Q)" || (echo 'usage: make query Q="your question"'; exit 1)
	$(PY) scripts/query_cli.py "$(Q)"

api:
	$(PY) -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000

web:
	cd frontend && npm run dev

dev:
	@trap 'kill 0' EXIT; \
	$(PY) -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000 & \
	( cd frontend && npm run dev ) & \
	wait

build-web:
	cd frontend && npm run build

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check backend scripts tests

smoke:
	$(PY) scripts/smoke_test.py

eval:
	$(PY) scripts/run_eval.py

eval-live:
	$(PY) scripts/run_eval.py --live

review:
	@test -f reports/review_scores.json || (echo "Create reports/review_scores.json first (see scripts/apply_review.py)"; exit 1)
	$(PY) scripts/apply_review.py --scores reports/review_scores.json

record:
	$(PY) scripts/record_fixtures.py

backup:
	$(PY) scripts/backup.py

clean:
	rm -rf $(VENV) frontend/node_modules frontend/dist vectorstore
