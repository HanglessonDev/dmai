# Mapa de leitura guiado — estudo de VTTs (para o app FastAPI)

**Data:** 2026-12-18 · Repos clonados em `F:\GitHub\Python\vtt-study\` (fora do repo `dmai`, pra não sujar o git):

```
F:\GitHub\Python\vtt-study\
├── PlanarAlly\   818 arquivos (18.5 MB) — servidor Python + cliente Vue/TS
├── st_vtt\       147 arquivos (1 MB)   — 100% FastAPI, o molde do seu stack
└── CozyVTT\      2606 arquivos (25.8 MB) — TS/Node full-stack (estudo de spec, não de stack)
```

**Tempo total estimado de leitura: ~4h30** (ordem abaixo). Leia `docs/pesquisa-vtt-open-source.md` antes para o contexto.

---

## Bloco 1 — `st_vtt` (2h) · o molde FastAPI

> É pequeno de propósito. Leia **tudo** — é o esqueleto do seu app.

| # | Arquivo | Linhas | O que aprender |
|---|---|---|---|
| 1 | `st_vtt/main.py` | 79 | Application factory: `lifespan`, `app.state` (config/db/hub/pack), router + `add_api_websocket_route("/ws")`, SPA fallback com proteção de path traversal. Copie essa estrutura. |
| 2 | `st_vtt/ws.py` | 276 | **O coração do realtime.** `Hub` com *outbox por cliente + writer task* (send nunca bloqueia; cliente lento é dropado com código 1013), `broadcast_ephemeral` (eventos não persistidos = o mesmo truque do "temporary" do PA), presence, `ref`/`ack` (request-response sobre WebSocket). |
| 3 | `st_vtt/service.py` | 672 | **Server-authoritative:** toda mutação persiste e retorna `Render` (callables que montam evento *por usuário* → dado GM-only nunca chega ao jogador). Esse padrão resolve consentimento/autorização de uma vez. |
| 4 | `st_vtt/patch.py` | 149 | Merge de edição concorrente com `diff-match-patch` (CRDT de texto). Base para "fichas vivas". |
| 5 | `st_vtt/perms.py` | 67 | `strip_for_user` / `visible_to` — autorização no *render*, não no cliente. |
| 6 | `st_vtt/db.py` | 264 | SQLite cru (sem ORM) — veja como ele faz migração e transação. |
| 7 | `st_vtt/dice.py` + `rolls.py` | 318 | Rolagem **server-side** com parser de expressão. Copie a ideia: cliente só exibe. |
| 8 | `st_vtt/content.py` | 895 | Content packs JSON + JSON Schema (`st-vtt validate/schema`). É o seu futuro "SRD import". |
| 9 | `st_vtt/cli.py`, `auth.py`, `characters.py` | 410 | CLI (`serve/validate/schema`), cookie assinado (itsdangerous), papéis gm/player. |
| 10 | `tests/conftest.py`, `test_api.py`, `test_hub.py` | — | Como testar FastAPI + WebSocket (httpx + `websockets`). |

**Não copiar:** a escolha de não ter mapa (ela é sheet-first) nem a stack de frontend Svelte — o seu cliente de mesa vai ser canvas.

---

## Bloco 2 — `PlanarAlly` (1h30) · protocolo + features de mesa

> Leia o servidor (Python). Do cliente Vue, leia só o que o mapa indica — é onde mora a dificuldade real (luz/visão).

| # | Arquivo | O que aprender |
|---|---|---|
| 1 | `ARCHITECTURE.md` | Já lido — conceitos: socket.io + `temporary` flag, namespaces (asset store vs core), `save.py` de migração de schemas. |
| 2 | `server/planarally.py` → `src/planarserver` | Entry point e bootstrap (2 linhas + main). |
| 3 | `src/api/socket/__init__.py` | 25 linhas: o dispatcher de eventos. Compare com `ws.py` do st_vtt — dois desenhos do mesmo problema. |
| 4 | `src/api/socket/connection.py` | 69 linhas: auth no connect, sessão, quem está na sala. |
| 5 | `src/api/socket/shape/__init__.py` + `shape/*` | 560+ linhas: **o handler mais importante** — tokens/shapes (mover, redimensionar, access control por ownership). É o evento nº 1 do seu VTT. |
| 6 | `src/api/models/shape/*`, `models/dice/*`, `models/initiative/*` | Modelos pydantic do protocolo. Note a granularidade fina (um arquivo por submodelo). |
| 7 | `server/generate_types.sh` + `pydantic-to-typescript` | **Padrão ouro:** tipos do cliente gerados a partir dos modelos do servidor. Copie para o seu (evita drift de protocolo). |
| 8 | `src/api/http/*` | Rotas HTTP fora do realtime (auth, rooms, assets). |
| 9 | Cliente: `game/layers/manager.ts`, `game/operations/`, `game/visibility/` | Draw loop por camadas, undo/redo, e o cálculo de visão (triangulação). **Não leia linha a linha** — saiba que existe e que eles planejam port p/ WebAssembly. Para v1 do seu app, recursive shadowcasting resolve. |

**Não copiar:** aiohttp + socket.io (você quer FastAPI), a organização por subdomínio (exagero para 1 dev), peewee (escolha SQLModel/SQLAlchemy 2).

---

## Bloco 3 — `CozyVTT` (1h) · spec de produto e features de mesa

> Backend é **Node/TS + Prisma** — não serve de stack pra você. O valor aqui é a *documentação*, que é das melhores do ecossistema.

| # | Arquivo | O que aprender |
|---|---|---|
| 1 | `backend/docs/WEBSOCKET_DOCUMENTATION.md` | 1237 linhas: inventário completo de eventos (token, fog, luz, memória de exploração, iniciativa, ciclo de sessão, chat/whisper, drawings, laser). Leia os itens 5, 6 e 7 (exemplo trabalhado de token + fog/luz). |
| 2 | `backend/docs/API_DOCUMENTATION.yaml` | 18k linhas: catálogo REST. Use como *checklist de features* (o que um VTT "completo" expõe). |
| 3 | `backend/prisma/schema.prisma` | **Modelo de dados de referência**: maps, walls, fog, lights, initiative, campaign, templates, `api_keys`, OpenID. Roube o modelo, não o código. |
| 4 | Migrações em `prisma/migrations/` | Uma aula de evolução incremental de schema (lights, fog, drawings, api keys, cada uma com data). |
| 5 | Padrões anotados no doc | **CRUD é REST, realtime é socket.io**; `map.changed` com *coalescing* (burst de mudanças → 1 evento a cada ≤100ms por mapa). Padrão esperto para o seu backend. |

**Bônus:** o bridge `cozyvtt-mcp` (repo separado, Python/MIT) mostra um cliente Python falando com o VTT via cookie de sessão + socket.io — o caminho exato da integração IA/dmai.

---

## "Copiar vs. não copiar" — decisão de uma página

| Padrão | Fonte | Ação no seu app |
|---|---|---|
| `main.py` factory + `app.state` + `/ws` route | st_vtt | **Copiar** |
| Hub com outbox/writer + drop de lento (1013) | st_vtt | **Copiar** |
| Mutação → persiste → `Render` por usuário | st_vtt | **Copiar** (server-authoritative) |
| `ref`/`ack` sobre WebSocket | st_vtt | **Copiar** |
| Rolagem server-side | st_vtt + PA | **Copiar** |
| Merge de texto (diff-match-patch) | st_vtt | **Copiar** na v1 de fichas |
| Tipos pydantic → TS gerados | PA | **Copiar** (script no CI) |
| Coalescing de eventos de mapa | CozyVTT | **Copiar** |
| CRUD em REST, realtime no socket | CozyVTT | **Copiar** |
| Modelo de dados (walls/fog/lights/initiative) | CozyVTT | **Adaptar** (SQLModel) |
| Visão por triangulação | PA cliente | **Substituir** por shadowcasting na v1 |
| aiohttp/socket.io/peewee/Vue/Svelte/Prisma | todos | **Não copiar** — FastAPI + seu cliente canvas |
| Namespaces/mod-api de módulos | PA | **Adiar** (v2+, e aí é diferencial) |

---

## Como rodar (se quiser ver funcionando antes de codar)

```powershell
# st_vtt — o mais rápido (Python 3.12+ e uv; Node 20+ só pro build do front)
cd F:\GitHub\Python\vtt-study\st_vtt
uv sync
cd frontend; npm install; npm run build; cd ..
Copy-Item config.example.json config.json
uv run st-vtt serve --reload     # http://localhost:8000

# PlanarAlly — servidor Python 3.13 + cliente Vue (pesado, só se for estudar o cliente)
cd F:\GitHub\Python\vtt-study\PlanarAlly\server
# uv sync && uv run planarally.py   (ver server/README.md e CONTRIBUTING.md)

# CozyVTT — docker-compose (opcional)
cd F:\GitHub\Python\vtt-study\CozyVTT
docker compose up               (ver .env.example)
```

---

## Próximo passo depois da leitura

Spike do zero no `dmai`: FastAPI + sala WebSocket + mover token (server-authoritative) + teste httpx — aplicando os 4 padrões "copiar" da tabela. Posso iniciar esse spike quando você mandar.