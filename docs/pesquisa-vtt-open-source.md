# Pesquisa: VTTs open-source para um app próprio (FastAPI + Python)

**Data:** 2026-12-18 · **Método:** GitHub API (stars, licença, stack, atividade) + leitura de README/ARCHITECTURE dos candidatos.
**Objetivo do projeto:** criar um VTT próprio para RPG. Stack alvo: FastAPI + ecossistema Python. Fork ou estudo de código existente.

---

## 1. Veredito rápido

- **Não existe hoje um VTT maduro com backend FastAPI.** O nicho "VTT Python-first com API moderna" está aberto.
- O ecossistema open-source é dominado por **JS/TS** (Foundry é fechado no core, mas o maior de todos).
- Os dois projetos **com servidor Python** que merecem atenção são **PlanarAlly** (MIT, maduro em features) e **st_vTT** (BSD-3, já é FastAPI, mas escopo enxuto).
- Recomendação: **estudar os dois + construir o backend FastAPI do zero**, reaproveitando protocolo e conceitos — não portar o PA inteiro (ver seção 4).

---

## 2. Panorama (verificado nas APIs do GitHub)

| Projeto | ★ | Licença | Stack | Último push | Observação |
|---|---|---|---|---|---|
| **[PlanarAlly](https://github.com/Kruptein/PlanarAlly)** | 567 | **MIT** | **servidor Python 3.13** (`aiohttp`, `python-socket.io`, `peewee`, `pydantic`); cliente Vue 3 + TS | 2026-12-10 | O mais completo com server Python: dynamic lighting, player vision (triangulação), initiative, floors, layers, infinite canvas, asset store, offline. Server é "muito menor que o cliente" (fácil de estudar). Mods via `mod-api`. |
| **[st_vtt / Shared Table](https://github.com/babolins/st_vtt)** | nova | **BSD-3** | **FastAPI + uvicorn + pydantic + anyio + itsdangerous + diff-match-patch**; frontend Vite; SQLite | 2026-12-10 | Sheet-first (PbtA/Stonetop), **sem battle map**. Merge simultâneo de texto (CRDT via diff-match-patch), papéis gm/player, content packs JSON. **É exatamente o stack alvo.** |
| [CozyVTT](https://github.com/CheekyChinchilla/CozyVTT) | 46 | AGPL-3.0 | TS full-stack (frontend + backend), Docker | 2026-12-17 | Self-hosted, "server-authoritative", mapas/tokens/luz/nevoeiro. Já tem ponte **MCP em Python** (`cozyvtt-mcp`) para um agente IA comandar a mesa. |
| [Atlas VTT](https://github.com/atlas-vtt/atlas-vtt) | 800 | AGPL-3.0 | TS (plugin Obsidian) | 2026-12-14 | Roda dentro do Obsidian: mapas, tokens, fog, initiative, vista separada do jogador. |
| [Above VTT](https://github.com/cyruzzo/AboveVTT) | 175 | AGPL-3.0 | JS (Electron) | 2026-12-16 | Maduro em features (DDB import, fog, chat, áudio). Código antigo/jQuery. |
| [Dungeoneer](https://github.com/Durtur/Dungeoneer) | 221 | AGPL-3.0 | JS (desktop Win/Mac) | 2026-01-24 | 5e focado: encounter creator, SRD DB, map tool com fog + dynamic lighting, initiative. |
| [Fari](https://github.com/farirpgs/fari-app) | 324 | AGPL-3.0 | React + Vite + **LiveBlocks** (backend pago) | 2026-01 (parado) | Colaboração depende de serviço pago. |
| [ogres](https://github.com/samcf/ogres) | 198 | AGPL-3.0 | Clojure | 2026-10-23 | Browser VTT minimalista, sem login. |
| [Rolisteam](https://github.com/Rolisteam/rolisteam) | 198 | — | C++/Qt | 2026-06-21 | Desktop clássico. |
| [MapTool](https://github.com/RPTools/maptool) | 942 | AGPL-3.0 | Java | muito ativo | O "dinossauro" funcional (vision blocking, macros). |
| [QtVTT](https://github.com/antoniotejada/QtVTT) | 34 | AGPL-3.0 | **Python + Qt** (arquivo único) | 2023-12 | Demo didática de VTT em Python. |
| [pyvtt](https://github.com/cgloeckner/pyvtt) | 36 | GPL-3.0 | **Python** | 2026-11-30 | Engine do ICVTT (ICRPG). Docker. |
| [taverna](https://github.com/EuManel/taverna) | nova | GPL-3.0 | **Python (PyQt6)** | 2026-11-21 | Desktop VTT, PT/EN, SRD 5e. Muito novo. |
| [gravewright](https://github.com/Gravewright/gravewright) | 8 | GPL-3.0 | **Python** | ativo | Map builder + mesa modular. |
| [turnipworks](https://github.com/giblfiz/turnipworks) | 2 | AGPL-3.0 | **Python** | 2026-11-30 | VTT 3D no browser. |
| [foundryvtt-docker](https://github.com/felddy/foundryvtt-docker) | 960 | MIT | Python (wrapper Docker) | ativo | Self-host do Foundry sem licença. |
| Foundry VTT core | — | **fechado** | JS/Electron + Node | — | O padrão da indústria; ecossistema de módulos enorme (`dnd5e` MIT, `ddb-importer` MIT). |

### 2.1 Adjacência IA/DM (relevante para o `dmai`)

| Projeto | ★ | Stack | O que é |
|---|---|---|---|
| [open-tabletop-gm](https://github.com/Bobby-Gray/open-tabletop-gm) | 76 | Python | Framework de **GM via LLM** (LLM-agnostic; OpenCode, LM Studio etc.), D&D 5e incluso. |
| [living-world-engine](https://github.com/BriScanlon/living-world-engine) | nova | Python | LangGraph + TerminusDB: simulador de mundo + DM multi-agente. |
| [ttrpg-gm](https://github.com/luckrucksack/ttrpg-gm) | nova | Python | AI GM self-hosted **para Foundry**, via ponte **MCP**. |
| [cozyvtt-mcp](https://github.com/yanjingzhaisun/cozyvtt-mcp) | nova | Python | Ponte MCP: agente IA comanda o CozyVTT (dados, tokens, iniciativa, fichas). |

**Leitura:** o movimento atual não é "fazer outro Foundry", é **VTT + agente IA no loop**. Um VTT Python-native já nasce com esse diferencial (MCP/HTTP tool-friendly).

---

## 3. Os dois candidatos Python, em detalhe

### PlanarAlly (MIT) — estudo de arquitetura + protocolo

- Servidor: `server/planarally.py` + `server/src/` (api/http, api/socket, models com peewee, `save.py` de migração de saves).
- Comunicação: **socket.io** (WebSocket com fallback polling). Eventos têm campo `temporary` (não persiste, só autoriza + retransmite). Namespaces separam asset-store do core do jogo. Fora da sessão, HTTP tradicional.
- Cliente Vue 3: `game/layers/manager.ts` (draw loop), `game/operations/` (undo/redo), `game/shapes/`, `game/visibility/` (triangulação de visão/luz — o código mais complexo do projeto, com plano declarado de port p/ WebAssembly).
- Tipos compartilhados: `pydantic-to-typescript` gera os tipos do cliente a partir dos models do servidor. Padrão excelente para copiar.

### st_vtt (BSD-3) — estudo de stack FastAPI

- `FastAPI 0.115 + uvicorn + pydantic 2.7 + anyio 4 + itsdangerous` (cookie de login) + `diff-match-patch` (merge de edição concorrente de texto nas fichas).
- WebSocket para updates ao vivo; SQLite por campanha; papéis gm/player; content packs em JSON com JSON Schema validado; CLI (`st-vtt serve/validate/schema`); testes com pytest + httpx + websockets; ruff + pyright.
- É o molde mais próximo do que você quer construir — recomendo ler o código dele **inteiro** (é pequeno).

---

## 4. Estratégia recomendada

**Não portar o PlanarAlly para FastAPI.** Razões: (a) o valor do PA está 80% no cliente (Vue/layers/visibility); (b) trocar socket.io → WebSocket puro do FastAPI perde o fallback de polling e mexe em todo o protocolo; (c) o trabalho é grande e mecânico, sem ganho de aprendizado.

**Caminho recomendado — "estudar 2, construir 1":**

1. **st_vtt como molde arquitetural** (FastAPI, WebSocket, papéis, CRDT de texto, testes).
2. **PlanarAlly como referência de produto/protocolo** (eventos por domínio, `temporary` flag, namespaces, migração de saves, mod-api, geração de tipos pydantic→TS).
3. **Construir o backend FastAPI do zero**, roadmap por valor:
   - **v0 (spike, 1–2 semanas):** sala + WebSocket + tokens arrastáveis + autorização básica + SQLite. Já fica jogável em LAN.
   - **v0.5:** mapas em tiles, pan/zoom, fog of war (polígonos), rolagem server-authoritative (lib `dice`), iniciativa, chat.
   - **v1:** ficha de personagem viva (merge concorrente), luz/visão (shadowcasting recursivo — simples e suficiente; ou estudar o `game/visibility` do PA), assets pipeline (upload → tiles/thumbnails com Pillow).
   - **v2 (diferencial):** ponte **MCP** / API de ferramentas para um agente IA comandar a mesa (rodar como "co-GM"), inspirado em `cozyvtt-mcp`/`ttrpg-gm`/`open-tabletop-gm` — aqui o `dmai` encaixa.

### Alertas de licença

- Fork de **AGPL** (CozyVTT, Dungeoneer, Atlas, ogres) obriga distribuir o derivado sob AGPL — compatível com "app próprio", mas limita futura dual-licensing.
- **MIT (PlanarAlly) e BSD-3 (st_vtt)** são as mais livres: copiar código e padrões sem amarras.
- **Foundry:** core fechado; só módulos/libraries (MIT) — não serve de base de fork.

### Riscos reais

- A dificíade #1 de um VTT **não é o CRUD**, é o cliente em tempo real + visão/luz. O server Python é a parte fácil; orce mais tempo para o cliente (canvas) que para o backend.
- Sync multi-cliente: defina cedo **server-authoritative** (cliente envia intenção, servidor valida e broadcast) — evita 90% das dores de consenso.
- Se um dia quiser multi-processo (2+ workers), WebSocket puro precisa de **backplane Redis** desde o desenho (pub/sub por sala).

---

## 5. Stack sugerida (referência)

| Camada | Escolha | Por quê |
|---|---|---|
| API | FastAPI + pydantic v2 | Alvo do projeto; modelos viram JSON Schema pro cliente |
| Realtime | WebSocket + heartbeat; Redis pub/sub p/ multi-worker | Padrão do st_vtt; backplane quando escalar |
| Dados | SQLModel/SQLAlchemy 2 + Alembic; SQLite (LAN) / PostgreSQL (público) | Migrações versionadas (PA tem `save.py` p/ isso) |
| Assets | Pillow (thumbnails/tiles) + storage local; servir via nginx | Pipeline simples e offline-friendly |
| Cliente | Pixi.js 8 (canvas 2D performático) | Camadas, pan/zoom, fog; alternativa Konva/Phaser |
| Visão/luz | Recursive shadowcasting (v1); estudar `visibility` do PA (v2) | Custo/benefício |
| Dice | lib Python server-side (`dice`) | Server-authoritative, auditável |
| Deploy | docker-compose (api + postgres + redis + nginx); Tailscale/LAN p/ grupo privado | Self-host é feature, não afterthought |
| IA (futuro) | MCP server expondo ações da mesa | Nicho: "VTT com co-GM nativo" |

---

## 6. Próximos passos possíveis

1. `git clone` dos 3 repos de estudo (PlanarAlly, st_vtt, CozyVTT) + leitura guiada (eu faço o mapa de leitura).
2. ADR de arquitetura deste VTT (decisões: server-authoritative, socket.io vs WS puro, SQLite vs Postgres, licença).
3. Spike: esqueleto FastAPI com sala WebSocket + 1 evento (mover token) + teste httpx.
4. Definir como o `dmai` conversa com o VTT (HTTP/MCP) — verificar antes o que o `dmai` já é.