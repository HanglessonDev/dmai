# Desenvolvimento do Caverna VTT

## Pré-requisitos

- **Python 3.13+** (`python --version`) — exigido pelo `astragal` (módulo dice)
- **Node.js 24+** (`node --version`)
- **npm** ou **pnpm** (pnpm é preferido, versão 11+)
- **uv** (gerenciador de dependências) — `uv --version`

### Python com pyenv

A versão fica em `backend/.python-version` (hoje `3.13.12`), lida pelo pyenv **e** pelo uv.

```bash
pyenv install 3.13.12
cd backend && pyenv local 3.13.12   # grava backend/.python-version
uv sync                             # uv usa o interpretador do pyenv
```

Se o uv tentar baixar um Python próprio em vez de usar o do pyenv:

```bash
UV_PYTHON_PREFERENCE=only-system uv sync
# ou aponte direto:
uv sync --python "$(pyenv prefix)/python.exe"
```

---

## Comandos principais

```bash
make dev        # sobe backend (:8000) + frontend (:5173)
make stop       # para tudo (via PID file)
make build      # build estático do frontend
make test       # pytest no backend + vitest nas funções puras do frontend
make install    # instala dependências (uv sync + npm install)
make clean      # remove node_modules, dist, .venv cache
```

### Alternativa (sem make)

```bash
python scripts/dev.py          # subir
python scripts/dev.py --stop   # parar
```

---

## Estrutura de diretórios

```
dmai/
├── backend/           # FastAPI (Python)
│   ├── app/          # código principal (main, config, ws, core, modules)
│   ├── dmai/         # CLI (pymupdf, adventure extraction)
│   ├── tests/        # pytest
│   └── pyproject.toml
├── frontend/          # Svelte 5 (Node)
│   ├── src/          # .svelte, .js
│   ├── css/          # design tokens + components
│   ├── dist/         # build (gerado)
│   └── package.json
└── docs/
```

---

## Fluxo de desenvolvimento

### 1. Instalar dependências

```bash
make install
```

### 2. Iniciar em modo desenvolvimento

```bash
make dev
```

Abra no navegador:
- **API:** `http://127.0.0.1:8000/docs` (OpenAPI + Swagger UI)
- **Web:** `http://localhost:5173` (Vite HMR)

### 3. Testes

```bash
make test                                  # backend + frontend

# só backend
uv run --directory backend pytest

# só frontend (vitest: dice-format.js, dice-animation.js)
cd frontend && npm test

# com coverage
uv run pytest --directory backend --cov=backend/app --cov-report=term-missing
```

### 4. Build de produção

```bash
make build
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

---

## Convenções de código

### Python

- Format: **ruff** (`ruff format .`)
- Lint: **ruff** (`ruff check .`)
- Type hints obrigatórios
- `pyproject.toml`: `[tool.ruff]`, `[tool.pytest]`
- Tests: `backend/tests/` com `pytest`, fixtures em `conftest.py`

### Svelte 5

- Runas (`$state`, `$props`, `$derived`, `$effect`)
- Semanas (`lib/components/`, `lib/stores/`)
- Build: Vite (`npm run build`)
- Lint: **eslint** + **prettier** (quando configurado)

---

## Variáveis de ambiente

Criar `.env` em `backend/`:

```env
VTT_ENABLED_MODULES=initiative,dice
VTT_DATABASE_URL=sqlite:///backend/vtt.db
VTT_FRONTEND_DIST=/caminho/absoluto/para/frontend/dist
VTT_ASSETS_DIR=backend/assets
VTT_MAX_CONNECTIONS=200
VTT_DICE_MAX_DICE=100
VTT_DICE_RATE_LIMIT=10/10s
VTT_DICE_3D=auto
```

## Papéis (Mestre/Jogador)

A camada fica em `backend/app/core/auth.py`, independentemente do módulo dice:

- senha do Mestre definida uma vez pela UI no computador do servidor (localhost);
  hash PBKDF2 na tabela `core_auth` do SQLite;
- login emite cookie HttpOnly assinado `vtt_gm_session`; papel da conexão WS
  registrado no `Hub` (`role_of`, `broadcast(roles=...)`);
- sem variável de ambiente nova nem edição de config.

**Testes:** `backend/tests/test_auth.py` (sessão/papéis) e
`backend/tests/test_dice_private.py` (isolamento de `gm_only` em WS/REST)

## Navegar a documentação

A documentação está organizada em MkDocs em `mkdocs.yml`:

```bash
pip install mkdocs mkdocs-material  # primeira vez
mkdocs serve                      # servidor local em http://127.0.0.1:8000
mkdocs build                      # gera site em site/
```

**Estrutura:**
- `docs/architecture/` — API de código e fluxo de dados
- `docs/specs/` — especificações de features
- `docs/adr/` — registros de decisão
- `docs/research/` — pesquisas e benchmark

---

## Debug

### Ver logs do backend

O `scripts/dev.py` mostra logs em tempo real com prefixos:
- `[api]` — uvicorn
- `[web]` — vite
- `[dev]` — script de start/stop

### Recriar `.venv`

```bash
rm -rf backend/.venv
cd backend && uv sync
```

### Recriar `node_modules`

```bash
rm -rf frontend/node_modules
cd frontend && npm install
```

---

## CI/CD (GitHub Actions)

- **Testes:** pytest no Python
- **Lint:** ruff (format + lint)
- **Typecheck:** ruff (Python) + Svelte check
- **Build:** `npm run build` → `frontend/dist/`

Branch `main` não recebe pushes diretos; use PRs.