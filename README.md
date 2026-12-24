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
| `VTT_MCP_TOKEN` | vazio | token Bearer legado do MCP; só vale se `VTT_MCP_TOKENS` estiver vazio; identidade `mcp-agent`/`gm`. |
| `VTT_MCP_TOKENS` | vazio | JSON com clientes MCP e `token_sha256`; recomendado para produção. |
| `VTT_DICE_RATE_LIMIT` | `10/10s` | limite de rolagens por ator. |
| `VTT_DATABASE_URL` | `sqlite:///backend/vtt.db` | SQLite local / Postgres nuvem |
| `VTT_FRONTEND_DIST` | `frontend/dist` | build estático servido |
| `VTT_ASSETS_DIR` | `backend/assets` | mapas e tokens |
| `VTT_MAX_CONNECTIONS` | `200` | limite do hub WS |

### Servidor MCP (agentes)

#### Endpoint e Transporte
- Streamable HTTP em `http://127.0.0.1:8000/mcp/`.
- Cliente envia `Authorization: Bearer <token-gerado>`.
- `/mcp` sem barra final redireciona para `/mcp/`.
- Sem token, token inválido ou nenhum cliente configurado: `401`.

#### Registro de Clientes Recomendado
- O servidor armazena apenas o `SHA-256` do token em `VTT_MCP_TOKENS`.
- O token puro reside apenas no cliente MCP.
- Exemplo de JSON (uma linha) com dois clientes:
  ```json
  [
    {"client_id": "agente-gm", "seat_id": "gm", "role": "gm", "token_sha256": "<sha256-hex-de-64-caracteres>"},
    {"client_id": "agente-alaric", "seat_id": "alaric", "role": "player", "token_sha256": "<sha256-hex-de-64-caracteres>"}
  ]
  ```
- Regras de validação: `client_id` e `seat_id` minúsculos (`[a-z0-9][a-z0-9_-]{0,63}`); `role` é `gm` ou `player`; `token_sha256` é hex minúsculo (64 chars); hash repetido é inválido; `seat` único por `client_id`.

#### Geração de Token e Hash
Use este comando para gerar credenciais:
```bash
python -c "import hashlib, secrets; t = secrets.token_urlsafe(32); print('token:', t); print('sha256:', hashlib.sha256(t.encode()).hexdigest())"
```
- `token` → cliente MCP.
- `sha256` → `VTT_MCP_TOKENS`.
- **Nunca commite** segredos ou arquivos `.env` com tokens reais.

#### Legado
- `VTT_MCP_TOKEN` permanece aceito apenas se `VTT_MCP_TOKENS` estiver vazio.
- Identidade fixa: `client_id="mcp-agent"`, `seat="gm"`, `role="gm"`.
- Definir legado e registro simultaneamente causa erro de inicialização.
- Migração: adicione o cliente no registro, atualize o cliente MCP, e remova `VTT_MCP_TOKEN`.

#### Rotação e Revogação
- Rotação: adicione nova entrada (mesmo ID/seat/role, novo hash); reinicie; atualize o cliente; remova hash antigo; reinicie.
- Revogação: remova a entrada e reinicie.

#### Tools e Permissões
| Tool | Argumentos | Permissões |
|---|---|---|
| `dice_roll` | `formula` (obr), `visibility` (opt, public/gm_only, def: public), `idempotency_key` (opt) | GM e player no `public`; só GM no `gm_only` |
| `initiative_list` | — | GM e player |
| `initiative_next` | `idempotency_key` (opt) | só GM |

#### Identidade e Schema
- `author`, `seed`, `actor`, `role`, `seat` **não são argumentos**. Identidade é extraída do `Bearer` token.
- Rolagens públicas geram broadcast `dice.result` via WebSocket.
- `gm_only` visível apenas por GMs no WebSocket.
- `rate_limit` (via `VTT_DICE_RATE_LIMIT`) aplicado por `client_id`.

#### Auditoria e Idempotência, resumo operacional
- Mutações (`dice_roll`, `initiative_next`) são auditadas (`AuditLog`): `client_id`, `seat_id`, `role`, `action`, `status` (ok/error), `error_code`.
- Leituras (`initiative_list`) não geram auditoria.
- `idempotency_key` (escopo: `client_id` + ação + chave; mesmos args devolvem a resposta gravada, args diferentes geram conflito) evita re-execução em caso de falha de conexão ou replay acidental.

## Decisões

- [ADR 0001](docs/adr/0001-arquitetura-modular.md) — monólito modular com registry
- [ADR 0002](docs/adr/0002-deploy-e-frontend.md) — local-first + container; Svelte 5 + Vite
- [ARCHITECTURE](docs/ARCHITECTURE.md) — API de código e fluxo de dados
