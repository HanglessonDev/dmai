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
from backend.core.registry import Module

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
├── __init__.py          # Module + register()
└── types.py             # Pydantic models (Entry, EntryCreate)
```

**Rotas:**
- `GET  /api/modules/initiative/entries` - lista
- `POST /api/modules/initiative/entries` - cria
- `DELETE /api/modules/initiative/entries/{id}` - remove
- `POST /api/modules/initiative/next` - próximo turno

**Estado:** `app.state.initiative: InitiativeState` (em memória)

### Módulo `dice` (spec 0001)

```
backend/app/modules/dice/
├── __init__.py     # Module + register(): rotas REST, handler WS dice.roll, app.state.dice (composition root)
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
O módulo é dono da tabela `dice_rolls`; o record `astragal-record/1` é a fonte de
verdade. O cliente nunca calcula resultado — `frontend/src/lib/dice.js` só faz
validação consultiva de sintaxe.

**Frontend dice:** `frontend/src/lib/dice-animation.js` (animação 2D determinística),
`frontend/src/lib/components/DiceTray2D.svelte` (usa animação 2D, sem RNG, valor final
sempre do record). O papel GM/jogador vem de `frontend/src/lib/stores/auth.svelte.js`;
o `DiceBar` mostra o toggle **“Só para mim”** só para GM e o `RollFeed` marca `gm_only`.

---

## Core (`backend/app/core/`)

### Papéis / autenticação de GM (`auth.py`)

Camada única e reutilizável por qualquer módulo (dados, chat sussurrado, fog etc.):

- `AuthService` (`app.state.auth`): senha do Mestre definida **uma vez** pela UI no
  computador do servidor (localhost; mín. 4 caracteres), hash PBKDF2-SHA256 persistido
  na tabela `core_auth` (SQLite via `sqlite3`; fallback em memória se o banco não for
  SQLite). Sem variável de ambiente obrigatória.
- Login emite cookie `vtt_gm_session` HttpOnly/SameSite=Lax assinado com HMAC-SHA256.
- `request_is_gm(request) -> bool` para rotas REST; no WebSocket o papel é fixado no
  `Hub.connect(websocket, role="gm"|"player")` a partir do cookie e consultado por
  `Hub.role_of(websocket)`.
- Rotas core: `GET /api/auth/session` (`{role, gm_configured, setup_allowed}`),
  `POST /api/auth/gm/setup`, `POST /api/auth/gm/login`, `POST /api/auth/gm/logout`.
- Para restringir broadcast a um papel: `hub.broadcast(msg, roles={"gm"})`.
- **Frontend:** `lib/stores/auth.svelte.js` espelha a sessão; `TopBar.svelte` concentra
  o modal de senha/entrar/sair. Ao trocar de papel, `App.svelte` reabre o WS e recarrega
  o histórico.

### Registry (`registry.py`)

- `Registry.add(Module)` — registra módulo
- `Registry.resolve(enabled: list[str])` — resolve dependências (topological order)
- `Registry.mount(app, enabled)` — monta rotas/eventos dos módulos habilitados

**Erros:**
- `UnknownModuleError` — módulo não registrado
- `MissingDependencyError` — dependência não encontrada
- `CircularDependencyError` — ciclo detectado

### Eventos (`events.py`)

Dispatcher de eventos WebSocket por **tabela** (não if-else):

```python
# registrar handler
dispatcher.on("chat", handler_chat)

# disparar evento
await dispatcher.dispatch("chat", {"text": "oi"}, websocket, app)
```

Handlery recebem: `(payload: dict, websocket, app)`

---

## WebSocket (`/ws`)

Conexão única por jogador. O `Hub` gerencia:

- `connect(ws, role="player")` - aceita, adiciona ao set e registra o papel
- `disconnect()` - remove (cliente e papel)
- `role_of(ws)` - papel da conexão (`"gm"` / `"player"`)
- `broadcast(message, exclude=None, roles=None)` - envia para todos ou só para os papéis em `roles` (ex.: `roles={"gm"}`)
- `send(ws, message)` - envia a um cliente

**Mensagens (JSON):**

```json
{"type": "chat", "text": "oi", "author": "Jogador"}
{"type": "welcome", "text": "Conectado ao servidor."}
{"type": "dice.result", "request_id": "c-1", "author": "Jogador", "visibility": "public", "roll": { "...": "RollEnvelope" }}
{"type": "dice.error", "request_id": "c-1", "code": "invalid_formula", "message": "...", "position": 3}
```

Cliente → servidor:

```json
{"type": "dice.roll", "request_id": "c-1", "expr": "2d6+1", "visibility": "public"}
```

`visibility` pode ser `"gm_only"`: só aceito de conexão GM e o `dice.result` é
entregue apenas a conexões GM (`hub.broadcast(..., roles={"gm"})`).

---

## Configuração (`backend/app/config.py`)

Variáveis `VTT_*` via `.env`:

```python
class Settings(BaseSettings):
    enabled_modules: tuple[str, ...] = ("initiative", "dice")  # módulos ativos
    dice_max_dice: int = 100                               # guarda do dice
    dice_rate_limit: str = "10/10s"                        # token bucket por conexão
    dice_3d: Literal["off", "on", "auto"] = "auto"         # exposto em /api/config
    database_url: str = "sqlite:///backend/vtt.db"         # local / Postgres
    frontend_dist: Path = <repo>/frontend/dist             # build estático
    assets_dir: Path = backend/assets                      # mapas, tokens
    max_connections: int = 200
```

Rotas core: `GET /api/health` (módulos montados + conexões), `GET /api/config`
(`{"dice_3d": ...}`) e `/api/auth/*` (sessão/papéis do Mestre; ver Core).

---

## Pipeline de build

```
frontend/src/*.svelte → frontend/dist/ → servido por FastAPI StaticFiles
                      ↑
                      npm run build / vite build
```

**Hospedagem:**
- `make dev` → backend :8000 + frontend :5173 (hot reload)
- `make build` → `frontend/dist/` estático
- Desdobramento: `uvicorn backend.app.main:app` ou Docker

---

## Fluxo de dados típico

1. **Cliente** → WebSocket envia `{"type": "dice.roll", "request_id": "c-1", "expr": "2d6+1"}`
2. **Backend** → `dispatcher.dispatch("dice.roll", ...)`
3. **Handler do módulo dice** → valida guardas, chama o astragal, persiste em SQLite
4. **Broadcast** → todos recebem `dice.result` com o mesmo record (fonte de verdade)
5. **Erro** → só quem pediu recebe `dice.error` (sem broadcast, sem persistir)

---

## Extensibilidade (fundo)

### Fase 1 (atual)
- Registry + Module `initiative`
- WS + dispatcher

### Fase 2
- Pacotes de conteúdo JSON + checksum
- `enabled` + `previousDefinition` (CozyVTT)
- Módulo `campaign` com assets

### Fase 3  
- Mods externos (zip + `mod.toml` + `modApi`)
- Marketplace

---

## Referências

- ADR 0001: `docs/adr/0001-arquitetura-modular.md`
- ADR 0002: `docs/adr/0002-deploy-e-frontend.md`
- Mapa de leitura: `docs/mapa-de-leitura-vtt.md`
- Frontend code: `frontend/src/lib/`