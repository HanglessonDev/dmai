# Arquitetura do Caverna VTT — Documentação da API de Código

## Visão geral

O Caverna VTT é um VTT auto-hospedado escrito em **FastAPI + Python 3.13**. A arquitetura é **monolítica modular** (ADR 0001): módulos internos com fronteiras claras, que podem ser ativados/desativados via configuração.

- **Backend:** `backend/app/` — FastAPI, WebSocket, dispatcher de eventos
- **Frontend:** `frontend/src/` — Svelte 5 + Tailwind (design system "Caverna")
- **CLI/dmai:** `backend/dmai/` — extração de PDF, limpeza de texto (módulo `ai_gm`)

---

## Módulos (`backend/app/modules/`)

Cada módulo expõe um `Module` declarativo:

```python
# backend/app/modules/<nome>/__init__.py
from app.core.registry import Module

module = Module(
    name="nome",
    version="0.1.0",
    depends_on=("outro",),
    provides=("capabilidade",),
    register=register,
    ui_slots={"bottom_bar": "my-component", "ws": "event-handler"},
)
```

### Contrato `Module`

| Campo | Tipo | Uso |
|---|---|---|
| `name` | `str` | identificador único |
| `version` | `str` | semântica opcional |
| `depends_on` | `tuple[str, ...]` | outros módulos obrigatórios |
| `provides` | `tuple[str, ...]` | capacidades declaradas |
| `register(app: FastAPI)` | `Callable` | registrar rotas, eventos WS, settings |
| `ui_slots` | `dict[str, str]` | pontos de extensão no frontend |

### Módulo de exemplo: `initiative`

```
backend/app/modules/initiative/
├── __init__.py          # Module + register() + Entry/EntryCreate/InitiativeState
└── gateway.py           # InitiativeGateway: mutações e broadcast
```

**Rotas:**
- `GET  /api/modules/initiative/entries` - lista (público pra mesa)
- `POST /api/modules/initiative/entries` - cria (GM-only)
- `DELETE /api/modules/initiative/entries/{id}` - remove (GM-only)
- `POST /api/modules/initiative/next` - próximo turno (GM-only)

**Estado:** `app.state.initiative: InitiativeState` (em memória)

### Módulo `dice` (spec 0001)

```
backend/app/modules/dice/
├── __init__.py     # Module + register(): rotas REST, handler WS dice.roll, app.state.dice (composition root)
├── gateway.py      # DiceGateway: rota de mutação + autorização + broadcast + rate limit
├── ports.py        # DiceEngine (Protocol), EngineError, VerifyResult — contrato do domínio
├── service.py      # DiceService: roll / history / verify / info (depende só do port)
├── engine.py       # adapter do astragal (único arquivo que importa a lib)
├── models.py       # RollEnvelope, DieView, DiceError, DiceErrorCode
├── store.py        # SQLite (aiosqlite) dono de dice_rolls + fallback em memória
└── limits.py       # guardas: expressão, dados, faces, termos, rate limit, 64 KB
```

**Rotas (prefixo `/api/modules/dice`):**
- `POST /roll` - rola (REST; `{"expr", "author"?, "visibility"?}`; `gm_only` exige GM)
- `GET  /rolls?limit=50&before_id=` - histórico persistido (mais novo primeiro; jogador não recebe `gm_only`)
- `GET  /rolls/{id}` - um envelope (`gm_only` = 404 para jogador)
- `GET  /rolls/{id}/verify` - revalida o record com a seed (`{ok, problems, warnings}`; `gm_only` = 404 para jogador)
- `GET  /packs` - biblioteca/versão/packs carregados

**Estado:** `app.state.dice: DiceService` (API pública para outros módulos).
O `DiceGateway` (`app.state.dice_gateway`) é o caminho único de mutação para REST, WS e MCP.

---

## Core (`backend/app/core/`)

### Papéis / autenticação de GM (`auth.py`)

Camada única e reutilizável por qualquer módulo:

- `AuthService` (`app.state.auth`): senha do Mestre persistida na tabela `core_auth`.
- `request_is_gm(request) -> bool` para rotas REST.
- `Hub.connect(websocket, role="gm"|"player")` para WebSockets.

### Registry (`registry.py`)

- `Registry.add(Module)` — registra módulo
- `Registry.resolve(enabled: list[str])` — resolve dependências

### Eventos (`events.py`)
Dispatcher de eventos WebSocket.

### Actors (`actors.py`)
- `Actor`: `client_id`, `seat_id`, `role`, `author`, `transport`, `rate_key`.
- Fábricas para MCP, REST e WS.

### Auditoria (`audit.py`)
- `AuditLog`: `start()`/`finish()` para mutações; campos `client_id`, `action`, `status` (ok/error), `error_code`, `idempotency_key_hash`.

### Idempotência (`idempotency.py`)
- Store em memória ou SQLite para ações mutáveis.

---

## WebSocket (`/ws`)

Hub de conexões:
- `broadcast(message, exclude=None, roles=None)` - envia para todos ou só para papéis em `roles` (ex.: `roles={"gm"}`).
- `send(ws, message)` - envia a um cliente.

---

## Configuração (`backend/app/config.py`)

Variáveis `VTT_*` via `.env`:

```python
class Settings(BaseSettings):
    enabled_modules: tuple[str, ...] = ("initiative", "dice", "mcp")
    mcp_token: str = ""                                    # legado; vale se mcp_tokens vazio
    mcp_tokens: list[McpClientConfig] = []                 # Registro de clientes (JSON)
    mcp_issuer_url: str = "http://localhost:8000"          # metadata OAuth MCP
    mcp_resource_url: str = "http://localhost:8000/mcp/"   # metadata OAuth MCP
    dice_rate_limit: str = "10/10s"                        # limite de rolagens por ator
    database_url: str = "sqlite:///backend/vtt.db"
    # ...
```

---

## Módulo `mcp` (specs 0002 e 0003)

```
backend/app/modules/mcp/
├── __init__.py     # Module + register(): constrói RegistryTokenVerifier, VttTools, build_server, monta /mcp
├── auth.py         # RegistryTokenVerifier, StaticTokenVerifier (legado)
├── server.py       # build_server(verifier, tools, ...), adaptador leem get_access_token()
└── tools.py        # VttTools: recebe gateways, métodos recebem Actor explícito
```

**Arquivos e responsabilidades:**
- `auth.py`: `RegistryTokenVerifier` armazena `token_sha256`, valida `client_id` e emite `AccessToken` com `vtt:access` e papéis. `StaticTokenVerifier` é legado interno.
- `tools.py`: `VttTools` expõe `dice_roll`, `initiative_list`, `initiative_next` delegando aos gateways (`DiceGateway`, `InitiativeGateway`) com `Actor` extraído do contexto.
- `server.py`: `build_server` recebe `verifier`, constrói `MCPServer`, registra tools com adaptadores que extraem identidade via `get_access_token()`.
- `__init__.py`: Monta `RegistryTokenVerifier` (escolhe entre registro e legado), instancia `VttTools` (com `dice_gateway`, `initiative_gateway`, `initiative`), chama `build_server`.

**Fluxo:** cliente MCP → `Bearer` → `RegistryTokenVerifier` → `AccessToken` → adaptador → `Actor` → `VttTools` → gateway → serviço/estado → auditoria/broadcast.

**Wiring:** `mcp.module` incluído em `default_modules()`.

---

## Referências

- ADR 0001: `docs/adr/0001-arquitetura-modular.md`
- ADR 0002: `docs/adr/0002-deploy-e-frontend.md`
