# Caverna VTT — dmai

VTT (virtual tabletop) próprio para RPG, com backend FastAPI + Python e frontend Svelte 5.

## Estrutura

Cada lado é um projeto autocontido: `backend/` é o projeto Python (uv) e `frontend/` é o projeto Node (Vite).

```
.
├── backend/                  # projeto Python (uv)
│   ├── pyproject.toml        # deps: fastapi, uvicorn, pydantic-settings, pymupdf
│   ├── uv.lock
│   ├── .python-version
│   ├── .venv/                # local, gitignored (recriado por `uv sync`)
│   ├── app/                  # servidor FastAPI
│   │   ├── main.py           # create_app, /ws, /api/health, SPA estática
│   │   ├── config.py         # Settings (VTT_* via env)
│   │   ├── ws.py             # Hub de conexões WebSocket
│   │   ├── core/
│   │   │   ├── auth.py       # AuthService (GM roles, JWT auth)
│   │   │   ├── registry.py   # Module + Registry (ADR 0001)
│   │   │   └── events.py     # dispatcher de eventos WS
│   │   └── modules/
│   │       └── initiative/   # módulo de exemplo (REST + estado próprio)
│   ├── dmai/                 # CLI/lib de IA do mestre (`python -m dmai`)
│   └── tests/                # pytest (registry, app, WS, SPA)
├── frontend/                 # projeto Node (Svelte 5 + Vite)
│   ├── package.json
│   ├── node_modules/         # local, gitignored
│   ├── css/                  # design system "Caverna" (CSS puro)
│   ├── src/                  # App.svelte, lib/components, lib/ws.js, lib/dice.js
│   ├── dist/                 # build servido pelo FastAPI (gerado)
│   └── example.html          # preview do design system
├── docs/                     # pesquisa, ADRs, mapa de leitura
└── README.md
```

## Rodar (modo local do mestre)

```bash
# 1. dependências e build do frontend (primeira vez ou após mudanças)
cd backend && uv sync && cd ..
cd frontend && npm install && npm run build && cd ..

# 2. subir o servidor
cd backend && uv run uvicorn app.main:app --reload
# abra http://127.0.0.1:8000

# expor para os jogadores (grátis, sem abrir porta)
cloudflared tunnel --url http://127.0.0.1:8000
```

De qualquer diretório: `uv run --directory backend uvicorn app.main:app --reload`.

### Papel de Mestre (GM)

Na primeira vez, abra o app **no computador onde o servidor roda** (`localhost`) e clique
em **Jogador** no topo para definir a senha do Mestre (mínimo 4 caracteres). Depois é só
entrar como Mestre de qualquer dispositivo usando essa senha. Nenhuma variável de
ambiente/config é necessária; a senha fica com hash no banco local.

Como Mestre, o `DiceBar` mostra o botão **“Só para mim”**: a rolagem `gm_only` é
entregue só a conexões de Mestre (WS e histórico/REST); jogadores não recebem nem o
resultado nem o registro. A mesma camada de papel (`app/core/auth.py`) é reutilizável
por outros módulos.

## Desenvolvimento

Um comando sobe os dois lados juntos (backend :8000 + Vite :5173, com logs prefixados `[api]`/`[web]` e Ctrl+C encerrando a árvore de processos):

```bash
make dev          # ou: python scripts/dev.py
make install      # uv sync + npm install
make build        # build estático do frontend
make test         # pytest no backend
```

Flags do `scripts/dev.py`: `--port 8010`, `--no-frontend`, `--no-backend`. Ele roda `uv sync`/`npm install` sozinho se `.venv`/`node_modules` faltarem.

```bash
# frontend com hot reload isolado (proxy /api e /ws para :8000)
cd frontend && npm run dev

# CLI dmai (extrair/limpar PDF de aventura)
cd backend && uv run python -m dmai extract --help
```

## Configuração (variáveis `VTT_*`, em `backend/.env`)

| Variável | Padrão | Uso |
|---|---|---|
| `VTT_ENABLED_MODULES` | `initiative,dice,mcp` | módulos internos ativos (lista ou `a,b`) |
| `VTT_MCP_TOKEN` | vazio | token Bearer do servidor MCP; vazio rejeita todas as requisições |
| `VTT_MCP_ISSUER_URL` | `http://localhost:8000` | issuer OAuth/OIDC do servidor MCP (metadata) |
| `VTT_MCP_RESOURCE_URL` | `http://localhost:8000/mcp/` | resource server URL do MCP (audience do token) |
| `VTT_DATABASE_URL` | `sqlite:///backend/vtt.db` | SQLite local / Postgres nuvem |
| `VTT_FRONTEND_DIST` | `frontend/dist` | build estático servido |
| `VTT_ASSETS_DIR` | `backend/assets` | mapas e tokens |
| `VTT_MAX_CONNECTIONS` | `200` | limite do hub WS |

## Servidor MCP (agentes)

O backend expõe um servidor MCP (Streamable HTTP) em `http://127.0.0.1:8000/mcp/`
(barra final obrigatória). Configure um token secreto e suba o servidor:

```bash
export VTT_MCP_TOKEN="troque-este-token"
uv run --directory backend uvicorn app.main:app --reload
```

O cliente MCP envia `Authorization: Bearer $VTT_MCP_TOKEN`. Tools disponíveis:
`dice_roll`, `initiative_list` e `initiative_next`. Sem `VTT_MCP_TOKEN` ou com token
errado o endpoint responde 401; somente Host localhost é aceito na fase 1.

## Decisões

- [ADR 0001](docs/adr/0001-arquitetura-modular.md) — monólito modular com registry
- [ADR 0002](docs/adr/0002-deploy-e-frontend.md) — local-first + container; Svelte 5 + Vite
- [ARCHITECTURE](docs/ARCHITECTURE.md) — API de código e fluxo de dados
