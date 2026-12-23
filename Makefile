.PHONY: dev install build test stop clean

# Sobe backend (FastAPI :8000) + frontend (Vite :5173)
dev:
	python scripts/dev.py

# Para os servidores (lê .vtt-dev-pids)
stop:
	python scripts/dev.py --stop

# Instala dependências dos dois lados
install:
	uv sync --directory backend
	cd frontend && npm install

# Build estático do frontend
build:
	cd frontend && npm run build

# Testes do backend + funções puras do frontend
test:
	uv run --directory backend pytest
	cd frontend && npm test

# Limpa artifacts (node_modules, dist, .venv cache)
clean: stop
	rm -rf frontend/node_modules frontend/dist
	rm -rf backend/.venv
	rm -rf __pycache__ frontend/__pycache__ backend/**/__pycache__
	@echo "cache limpo"