# Comandos do projeto. Veja CLAUDE.md. Receitas em POSIX sh (CI em Linux; no Windows, Git Bash).
.DEFAULT_GOAL := help
SHELL := /bin/sh
UV ?= uv
NPM ?= npm

.PHONY: help setup test test-py test-web test-e2e web-mock lint lint-py lint-web openapi openapi-check \
        status status-check demo eval eval-segmentacao eval-filtro-vetorial eval-mini api web pipeline

help: ## lista os alvos
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

setup: ## instala dependências do backend e do frontend
	$(UV) sync --frozen
	cd frontend && $(NPM) ci

test: test-py test-web ## testes unitários e de contrato (sem rede)

test-py:
	$(UV) run pytest

test-web:
	cd frontend && $(NPM) test

lint: lint-py lint-web openapi-check status-check ## ruff, mypy, tsc, eslint, diff do OpenAPI e dos tipos, status das specs

lint-py:
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	$(UV) run mypy --strict backend/core/diarios_core backend/core/tests
	$(UV) run mypy backend/api backend/pipeline backend/eval tests

lint-web:
	cd frontend && $(NPM) run lint
	cd frontend && $(NPM) run typecheck

openapi: ## gera contract/openapi.json e os tipos do front
	$(UV) run python -m diarios_api.openapi
	cd frontend && $(NPM) run gen:api

openapi-check: ## falha se contract/openapi.json ou frontend/src/api/schema.d.ts divergirem do gerado (R00.4, R00.5)
	$(UV) run python -m diarios_api.openapi --check
	cd frontend && $(NPM) run check:api

status: ## regenera docs/status.md e o status das specs a partir dos marcadores das tarefas
	$(UV) run python scripts/status_specs.py

status-check: ## falha se docs/status.md ou o status das specs estiverem desatualizados
	$(UV) run python scripts/status_specs.py --check

api: ## sobe a API local
	$(UV) run uvicorn diarios_api.main:app --reload --port 8000

web: ## sobe o front local contra a API local
	cd frontend && $(NPM) run dev

web-mock: ## sobe o front local com a API simulada (MSW e exemplos do contrato), sem backend
	cd frontend && $(NPM) run dev:mock

test-e2e: ## smoke test do front no Playwright, contra o modo mock
	cd frontend && $(NPM) run test:e2e

demo: ## fatia vertical: 1 município, da ingestão à busca no terminal
	@echo "make demo: ainda não implementado (marco M1, specs 05, 04, 03)." >&2; exit 1

eval: ## avaliação completa sobre o índice local
	@echo "make eval: ainda não implementado (spec 07)." >&2; exit 1

eval-segmentacao: ## F1 de fronteiras e acurácia de tipo da segmentação contra a amostra anotada (R04.12)
	$(UV) run python -m diarios_eval.segmentacao avaliar --saida data/eval/resultados/segmentacao.json

eval-filtro-vetorial: ## latência e cobertura das estratégias de filtro do vetorial num índice sintético (ADR 0009)
	$(UV) run python -m diarios_eval.filtro_vetorial --chunks 80000 --saida data/eval/resultados/filtro_vetorial.json

eval-mini: ## avaliação reduzida (usada no CI)
	@echo "make eval-mini: ainda não implementado (spec 07)." >&2; exit 1

pipeline: ## executa a pipeline completa (aceita MUNICIPIO= e DESDE=)
	@echo "make pipeline: ainda não implementado (specs 05 a 08)." >&2; exit 1
