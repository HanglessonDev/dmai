# Módulos

## Estrutura de Módulos

Cada módulo expõe um `Module` declarativo em `backend/app/modules/<nome>/__init__.py`:

```python
module = Module(
    name="nome",
    version="0.1.0",
    depends_on=("outro",),
    provides=("capabilidade",),
    register=register,
    ui_slots={"bottom_bar": "my-component", "ws": "event-handler"},
)
```

---

## Módulo Initiative

**Local:** `backend/app/modules/initiative/`

| Arquivo | Função |
|---------|--------|
| `__init__.py` | Module + register() |
| `types.py` | Pydantic models (Entry, EntryCreate) |

### Rotas
- `GET  /api/modules/initiative/entries` - lista
- `POST /api/modules/initiative/entries` - cria
- `DELETE /api/modules/initiative/entries/{id}` - remove
- `POST /api/modules/initiative/next` - próximo turno

### Estado
`app.state.initiative: InitiativeState` (em memória)

---

## Módulo Dice

**Local:** `backend/app/modules/dice/`

| Arquivo | Função |
|---------|--------|
| `__init__.py` | Module + register() |
| `ports.py` | DiceEngine (Protocol), EngineError, VerifyResult |
| `service.py` | DiceService (roll/history/verify) |
| `engine.py` | adapter astragal 0.1.0 |
| `models.py` | RollEnvelope, DieView, DiceError |
| `store.py` | SQLite (aiosqlite) |
| `limits.py` | guardas de abuso |

### REST API (`/api/modules/dice`)

| Método | Rota | Função |
|--------|------|--------|
| `POST` | `/roll` | rolar (gm_only exige GM) |
| `GET` | `/rolls` | histórico paginado |
| `GET` | `/rolls/{id}` | um envelope |
| `GET` | `/rolls/{id}/verify` | revalida record |
| `GET` | `/packs` | biblioteca de packs |

### WebSocket

```json
Cliente → Servidor:
{"type": "dice.roll", "request_id": "c-7f3a", "expr": "2d6+1", "visibility": "public"}

Servidor → Todos:
{"type": "dice.result", "request_id": "c-7f3a", "author": "Player", "visibility": "public", "roll": {...}}
```

### Visibilidade: gm_only

Quando `visibility: "gm_only"`:
- **Apenas GM** pode enviar a rolagem
- **Apenas GM** recebe o `dice.result`
- Jogador recebe `dice.error` com `invalid_visibility`

### Estado
`app.state.dice: DiceService` — API pública para outros módulos

### Frontend Dice

| Arquivo | Função |
|---------|--------|
| `lib/dice-animation.js` | animação 2D determinística |
| `lib/components/DiceTray2D.svelte` | renderização animada |
| `lib/stores/rolls.svelte.js` | histórico |
| `lib/stores/auth.svelte.js` | controle de papel |

---

## WebSocket Hub (app/ws.py)

O `Hub` gerencia conexões com papéis:

```python
# Conectar com papel
connect(ws, role="player")  # or role="gm"

# Consultar papel
role_of(ws)  # → "gm" / "player"

# Broadcast filtrado
broadcast({"type": "message"}, roles={"gm"})
```

### Mensagens (JSON)

```json
{"type": "chat", "text": "oi", "author": "Player"}
{"type": "dice.result", "roll": {...}}
{"type": "dice.error", "request_id": "c-1", "code": "invalid_formula", "message": "..."}
```