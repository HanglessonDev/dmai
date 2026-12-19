.PHONY: dev install build test

# Sobe backend (FastAPI :8000) + frontend (Vite :5173)
dev:
	python scripts/dev.py

# Instala dependências dos dois lados
install:
	uv sync --directory backend
	cd frontend && npm install

# Build estático do frontend (servido pelo FastAPI)
build:
	cd frontend && npm run build

# Testes do backend
test:
	uv run --directory backend pytest
