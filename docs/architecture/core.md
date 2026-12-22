# Core — Camada Central

## Auth (app/core/auth.py)

Camada única e reutilizável por qualquer módulo (dados, chat sussurrado, fog etc.):

### AuthService
- **Senha do Mestre** definida **uma vez** pela UI no computador do servidor (localhost; mín. 4 caracteres)
- **Hash PBKDF2-SHA256** persistido na tabela `core_auth` (SQLite via `sqlite3`; fallback em memória)
- **Sem variável de ambiente obrigatória**

### Rotas
| Método | Rota | Descrição |
|--------|------|-------------|
| `GET` | `/api/auth/session` | `{role, gm_configured, setup_allowed}` |
| `POST` | `/api/auth/gm/setup` | Define senha do Mestre |
| `POST` | `/api/auth/gm/login` | Login como GM |
| `POST` | `/api/auth/gm/logout` | Logout |

### Segurança
- Cookie `vtt_gm_session` **HttpOnly**/**SameSite=Lax** assinado com HMAC-SHA256
- Para restringir broadcast: `hub.broadcast(msg, roles={"gm"})`
- **Frontend:** `lib/stores/auth.svelte.js` espelha a sessão

## Registry (app/core/registry.py)

Gerenciamento de módulos:

```python
module = Module(
    name="dice",
    version="0.1.0",
    depends_on=(),
    provides=("dice",),
    register=register,
    ui_slots={"bottom_bar": "dice-bar", "ws": "dice-event-handler"},
)
```

### Registro
- `Registry.add(Module)` — registra módulo
- `Registry.resolve(enabled: list[str])` — resolve dependências (topological order)
- `Registry.mount(app, enabled)` — monta rotas/eventos dos módulos habilitados

### Erros
- `UnknownModuleError` — módulo não registrado
- `MissingDependencyError` — dependência não encontrada
- `CircularDependencyError` — ciclo detectado

## Eventos (app/core/events.py)

Dispatcher de eventos WebSocket por **tabela** (não if-else):

```python
# registrar handler
dispatcher.on("chat", handler_chat)

# disparar evento
await dispatcher.dispatch("chat", {"text": "oi"}, websocket, app)
```

Handlery recebem: `(payload: dict, websocket, app)`