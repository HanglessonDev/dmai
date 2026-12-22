# Arquitetura do Caverna VTT — Documentação da API de Código

## Visão geral

O Caverna VTT é um VTT auto-hospedado escrito em **FastAPI + Python 3.12**. A arquitetura é **monolítica modular** (ADR 0001): módulos internos com fronteiras claras, que podem ser ativados/desativados via configuração.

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
- `GET  /api/modules/initiative/entries` — lista
- `POST /api/modules/initiative/entries` — cria
- `DELETE /api/modules/initiative/entries/{id}` — remove
- `POST /api/modules/initiative/next` — próximo turno

**Estado:** `app.state.initiative: InitiativeState` (em memória)

---

## Core (`backend/app/core/`)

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

- `connect()` — aceita, adiciona ao set
- `disconnect()` — remove
- `broadcast(message)` — envia para todos (exceto excluído)
- `send(ws, message)` — envia a um cliente

**Mensagens (JSON):**

```json
{"type": "chat", "text": "oi", "author": "Jogador"}
{"type": "roll", "expression": "2d6+1", "total": 7, "rolls": [3, 4]}
{"type": "welcome", "text": "Conectado ao servidor."}
```

---

## Configuração (`backend/app/config.py`)

Variáveis `VTT_*` via `.env`:

```python
class Settings(BaseSettings):
    enabled_modules: tuple[str, ...] = ("initiative",)  # módulos ativos
    database_url: str = "sqlite:///backend/vtt.db"       # local / Postgres
    frontend_dist: Path = <repo>/frontend/dist           # build estático
    assets_dir: Path = backend/assets                     # mapas, tokens
    max_connections: int = 200
```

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

1. **Cliente** → WebSocket envia `{"type": "dice", "expr": "2d6+1"}`
2. **Backend** → `dispatcher.dispatch("dice", ...)` 
3. **Handler dice** → rola dados server-side, retorna `{"type": "roll", ...}`
4. **Broadcast** → todos recebem resultado idêntico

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