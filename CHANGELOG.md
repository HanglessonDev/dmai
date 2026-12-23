# Changelog

Formato: entrada = SHA curto → data → resumo conciso → arquivos + links.

---

## [Unreleased]

---

### `63587c2` — Docs: errata da spec 0002, arquitetura e roadmap

**docs/**
- `specs/0002-servidor-mcp.md` — status Implementado + errata (`seed` removido da tool
  `dice_roll`; `visibility` tipada como `Literal["public", "gm_only"]`).
- `ARCHITECTURE.md` — iniciativa com mutações GM-only e estado no pacote; exemplos de
  config atualizados.
- `ROADMAP-AGENTES.md` — F1 inclui idempotência e orquestração compartilhada; notas de
  chat não confiável e observabilidade.

---

### `f7ac1c1` — Fix: `dice_roll` sem seed, visibility tipada e imports públicos

**backend/**
- `app/modules/mcp/tools.py` — tool sem `seed` (reservado a teste/replay interno),
  `visibility: Literal["public", "gm_only"]`, imports públicos via `app.modules.*`.
- `app/modules/dice/__init__.py` — `__all__` define API pública do módulo.
- `tests/` — cobertura de `ToolError`, schema sem seed/enum de visibility, host remoto
  recusado (421), teste de fronteira de imports entre módulos e nome do teste de packs.

---

### `f9642b3` — Fix: hub WS resiliente

**backend/**
- `app/ws.py` — broadcast concorrente com timeout por socket (cliente lento não bloqueia
  os demais), reserva de vaga antes do `accept()`, validação de papel e contagem de
  conexões pendentes.
- `app/main.py` — `author` do chat sanitizado (trim/limite de 80).
- `tests/test_ws_hub.py` (novo) — papéis, exclusão, cliente morto/lento, limite
  concorrente e papel inválido.

---

### `e227334` — Fix: iniciativa preserva turno e mutação GM-only

**backend/**
- `app/modules/initiative/__init__.py` — turno atual preservado ao adicionar/remover
  entradas (inclusive remoção do atual), desempate estável por ordem de criação,
  `name` com trim, `value` estrito e rotas de mutação (`POST`/`DELETE`/`next`) GM-only.
- `tests/test_initiative.py` (novo) e `tests/test_app.py` — cenários de turno, validação
  e 403 para jogador.

---

### `3bdec2c` — Fix: limites de configuração e ambiente isolado nos testes

**backend/**
- `app/config.py` — `Field` com limites/validação em `mcp_token`, `dice_max_dice` e
  `max_connections`.
- `tests/test_config.py`, `tests/conftest.py` — defaults/overrides de `mcp_token`,
  `_env_file=None` e limpeza de `VTT_*` nos testes.

---

### `c1e253c` — Fix: sessão GM revogável e token com expiração

**backend/**
- `app/core/auth.py` — token de sessão GM v1 com nonce + timestamp e validação de
  idade; logout revoga no servidor (rotaciona secret), invalidando cookie copiado.

---

### `ffc39e1` — AGENTS.md para orquestradores

**docs/**
- `AGENTS.md` (novo) — guia do repositório para agentes: mapa/arquitetura, fluxo de
  delegação e validação (dispatch + contrato de resposta), git/CHANGELOG, comandos de
  verificação, gotchas de testes/MCP e conexão de cliente OpenCode.

---

### `2531ab0` — Docs: módulo MCP, desenvolvimento e roadmap de agentes

**docs/**
- `ARCHITECTURE.md` — subseção do módulo `mcp` (arquivos, auth, tools, wiring/lifespan,
  config, fluxo HTTP e nota de fase).
- `DEVELOPMENT.md` — seção "Servidor MCP (agentes)": ativar, rodar, conectar
  OpenCode/curl, testes e segurança.
- `ROADMAP-AGENTES.md` (novo) — visão, estado atual, lacunas conhecidas, fases F1–F5
  (spec 0003+), critérios de pronto e riscos/princípios.
- `index.md` e `mkdocs.yml` — roadmap listado e indexado na seção "Roadmap" do `ask-ai`.

---

### `9dc9474` — Feat: URLs OAuth do servidor MCP configuráveis

**backend/**
- `app/config.py` — `mcp_issuer_url` (`VTT_MCP_ISSUER_URL`) e `mcp_resource_url`
  (`VTT_MCP_RESOURCE_URL`).
- `app/modules/mcp/server.py` / `__init__.py` — `build_server(..., *, issuer_url,
  resource_url)` com defaults atuais; `register` repassa das settings.
- `tests/test_config.py` — 4 testes de defaults/override por env; suíte: 83 testes backend.
- `.env.example` (novo) — todas as variáveis `VTT_*` comentadas.

**docs/**
- `README.md` — tabela de configuração com as duas novas variáveis.

---

### `f42c3c9` — MkDocs: spec 0002 indexada no plugin ask-ai

**docs/**
- `mkdocs.yml` — `docs/specs/0002-servidor-mcp.md` adicionada à seção "Especificações" do `ask-ai`;
  build gera `site/specs/0002-servidor-mcp/` e indexa no `search_index.json`.

---

### `07c907e` — Testes: cobertura do servidor MCP ampliada

**backend/**
- `tests/test_mcp_app.py` — fluxo HTTP real autenticado (`initialize` → `Mcp-Session-Id` →
  `tools/list` → `tools/call`), fail-closed com `mcp_token=""`, app sem módulo `mcp`
  (lifespan ok, `/mcp/` → 404) e `/mcp` sem barra → `307` para `/mcp/`.
- `tests/test_mcp_tools.py` — `dice_roll` via Client em memória: defaults
  (`author="MCP"`, `visibility="public"`, `seed`), `gm_only`, erro `invalid_visibility`;
  defaults no `inputSchema`.
- Suíte: 79 testes backend.

---

### `4a5f412` — Fix: `VTT_ENABLED_MODULES` em CSV ou JSON no ambiente

**backend/**
- `app/config.py` — `enabled_modules` com `Annotated[tuple[str, ...], NoDecode]` (evita o
  JSON-decode do pydantic-settings antes do validator); validator aceita `"a,b"`, JSON array
  e lista/tupla.
- `tests/test_config.py` (novo) — 7 testes de parsing/defaults.

---

### `427533c` — Servidor MCP (spec 0002): auth Bearer estático, tools e wiring

**backend/**
- `app/modules/mcp/` (novo) — `auth.py` (`StaticTokenVerifier` com `hmac.compare_digest`),
  `tools.py` (`VttTools`: `dice_roll`, `initiative_list`, `initiative_next`; `DiceError` →
  `ToolError`), `server.py` (`build_server` com `AuthSettings` scope `gm` e
  `validate_token_resource=False`), `__init__.py` (`register` monta `/mcp` Streamable HTTP com
  `json_response=True` e guarda `app.state.mcp`/`mcp_session_manager`).
- `app/main.py` — módulo `mcp` em `default_modules()` e lifespan executando
  `session_manager.run()`.
- `app/config.py` — `mcp` entre os módulos padrão e `mcp_token` (`VTT_MCP_TOKEN`); dependência
  `mcp==2.4.1` (`pyproject.toml`/`uv.lock`).
- Testes: `test_mcp_auth.py`, `test_mcp_tools.py`, `test_mcp_app.py`; `test_app.py` espera
  `["initiative", "dice", "mcp"]`.

**docs/**
- `README.md` — `VTT_ENABLED_MODULES` padrão `initiative,dice,mcp`, `VTT_MCP_TOKEN` e seção
  "Servidor MCP (agentes)" (endpoint `/mcp/`, Bearer, tools).

---

### `6bd99ac` — Papéis GM/jogador no core + rolagens privadas (`gm_only`)

**backend/**
- `app/core/auth.py` (novo) — camada reutilizável de papéis: senha do Mestre definida
  via localhost (PBKDF2-SHA256 persistido em `core_auth`), cookie HttpOnly assinado
  (`vtt_gm_session`), rotas `/api/auth/session`, `/api/auth/gm/{setup,login,logout}`,
  `request_is_gm(request)`; fallback em memória para banco não-SQLite.
- `app/ws.py` — `Hub` com papel por conexão: `connect(role=...)`, `role_of(ws)` e
  `broadcast(..., roles=...)` para restringir eventos a um papel.
- `app/main.py` — instancia `AuthService` em `app.state.auth`, registra rotas de auth e
  conecta o WS com papel `gm`/`player` lido do cookie.
- `app/modules/dice/` — `service.py` aceita `public` e `gm_only` e filtra histórico/
  get/verify por `include_private`; `store.py` lista só públicas quando pedido;
  `__init__.py` bloqueia `gm_only` de jogador em WS/REST e faz broadcast só para GM.
- Testes: `test_auth.py` e `test_dice_private.py` (isolamento WS/REST, jogador não pode
  pedir, paginação filtra privadas, persistência após restart) + ajustes em
  `test_dice_engine.py`/`test_dice_verify.py` e `dice-animation.test.js` (independência
  de dados).

**frontend/**
- `lib/stores/auth.svelte.js` (novo) — estado do papel/sessão (`gm`/`player`).
- `TopBar.svelte` — seletor Jogador/Mestre + modal para definir senha (localhost) ou
  entrar/sair como Mestre.
- `DiceBar.svelte` / `BottomBar.svelte` — toggle **“Só para mim”** (`gm_only`) visível
  só para GM; envia `visibility` no `dice.roll`.
- `RollFeed.svelte` — badge/cartão “Só para o mestre” para rolagens privadas.
- `App.svelte` / `ws.js` — reabre o WS e recarrega histórico ao trocar de papel
  (`reconnect`); `rolls.svelte.js` atualiza `latest` no `replaceHistory`.

**docs/**
- `docs/specs/0001-modulo-dice.md` (Q4/Q11, segurança, rotas, WS, testes),
  `ARCHITECTURE.md` (core auth, Hub com papéis), `DEVELOPMENT.md`, `README.md`.

---

### `c3ae79a` - F4: animação 2D determinística no DiceTray2D

**frontend/**
- `lib/dice-animation.js` — lógica determinística da animação: `parseSides`, `coprimeStrides`,
  `rollFrames(face, sides, steps, index)` (sequência determinística de faces; último quadro
  é sempre `face` do record; sem RNG), `rollPlan(face, sides, index)` (frames, stepMs,
  delay com stagger 32ms limitado a 14 passos; duração 520ms);
- `lib/dice-animation.test.js` — testes vitest para a lógica determinística;
- `lib/components/DiceTray2D.svelte` — animação cinemática 2D com keyframes CSS
  (throw/tumble/land), TROCA de faces via requestAnimationFrame; todos os dados exibem
  **NÚMEROS** (sem pips); descartados apagados/riscados; animação sempre exibida (~520 ms,
  sem depender de `prefers-reduced-motion` ou config do navegador); sem dependência 3D.
- `css/design-tokens.css` — removido "Roboto" do fallback de fonte (evita aviso de
  visibilidade de fonte no Firefox).

**docs/**
- `docs/specs/0001-modulo-dice.md` — atualizado com F4 implementada, 3D adiado;
- `ARCHITECTURE.md` / `DEVELOPMENT.md` — atualizados com `dice-animation.js` e `DiceTray2D.svelte`.

---

### `a1f9eff` — Módulo `dice` (spec 0001, F1–F3)

**backend/**
- `app/modules/dice/` — módulo server-authoritative: `ports.py` (`DiceEngine` Protocol +
  `EngineError`/`VerifyResult`), `engine.py` (adapter astragal 0.1.0, packs `SHIPPED`),
  `service.py` (`DiceService` em `app.state.dice`, depende só do port), `models.py`
  (`RollEnvelope`/`DieView`/`DiceError`), `store.py` (SQLite via `aiosqlite` + fallback
  em memória, atrás de `RollStore` Protocol), `limits.py` (200 chars, 100 dados, 1000
  faces, 20 termos, 10/10s, 64 KB)
- Rotas REST `/api/modules/dice/{roll,rolls,rolls/{id},rolls/{id}/verify,packs}`
- WS `dice.roll` → broadcast `dice.result` (mesmo record persistido); erros só para quem
  pediu (`dice.error` com `code`/`position`); rate limit por conexão
- `app/config.py` — `dice_max_dice`, `dice_rate_limit`, `dice_3d`; `enabled_modules` agora
  inclui `dice`; `GET /api/config`; dependências `astragal==0.1.0` + `aiosqlite`
- Testes: `test_dice_engine.py`, `test_dice_limits.py`, `test_dice_ws.py`,
  `test_dice_store.py`, `test_dice_verify.py`, `test_dice_architecture.py` (fronteira:
  só `engine.py` importa `astragal`, só `store.py` importa `aiosqlite`; serviço roda com
  engine falso via port) + `conftest.py`

**frontend/**
- `lib/dice.js` — sobe para validação consultiva (sem RNG); `lib/dice-format.js` (funções
  puras); `lib/stores/rolls.svelte.js` (estado + `applyResult`/`replaceHistory`)
- `DiceBar.svelte` — envia `dice.roll` (spinner/estado "rolando", erro inline, offline
  desabilita), `RollFeed.svelte` + `DiceTray2D.svelte` (2D CSS pousa no valor do record,
  `aria-live`, `prefers-reduced-motion`), aba "Rolagens" no `RightPanel`
- `App.svelte` — resultado via WS, histórico em `GET /rolls` na reconexão; sem RNG local
- `vitest` + `src/lib/dice-format.test.js`; `make test` roda pytest + vitest

**docs/**
- `docs/specs/0001-modulo-dice.md` aprovada (Q1–Q10 decididas; F4/3D adiada)
- `ARCHITECTURE.md` / `DEVELOPMENT.md` atualizados (módulo dice, WS, config, testes)

**Próximos passos planejados:**
- Fase 4 do dice: renderer 3D atrás de `VTT_DICE_3D` (`@planarally/dice` + snap, spike)
- Fase 2: Pacotes de conteúdo JSON + checksum
- Fase 3: Mods externos (zip + modApi)

---

## [v0.1.0] — 2026-12-21

### `35904ec` — Fundação do Caverna VTT

**backend/** (FastAPI modular)
- `app/main.py` — fábrica de app, `/api/health`, `/ws`, SPA fallback
- `app/config.py` — Settings (VTT_*) via pydantic-settings
- `app/ws.py` — Hub de conexões WebSocket (máximo 200)
- `app/core/registry.py` — Module + Registry (depends_on, provides, register)
- `app/core/events.py` — dispatcher de eventos por tabela
- `app/modules/initiative/` — CRUD de iniciativa + API REST

**frontend/** (Svelte 5)
- `src/App.svelte` — layout completo (TopBar, Sidebar, Canvas, RightPanel, BottomBar)
- Componentes: TableCanvas (pan/zoom/drag/grid), Inspector, Chat, DiceBar, Initiative, TopBar, Sidebar, RightPanel, BottomBar
- Design system "Caverna" (CSS: tokens, cores dark ultra, flat, 4-8px raio)
- `lib/ws.js` — cliente WebSocket com reconexão exponencial
- `lib/dice.js` — parser de dados (`2d6+1`, `d20`)

**docs/**
- `pesquisa-vtt-open-source.md` — panorama de VTTs (PlanarAlly, st_vtt, CozyVTT, Foundry, Roll20, Owlbear)
- `pesquisa-vtt-ui-ux.md` — análise de UX, diretrizes, roadmap 5 fases
- `mapa-de-leitura-vtt.md` — ordem de leitura dos clones
- `adr/0001-arquitetura-modular.md` — contrato Module, registry
- `adr/0002-deploy-e-frontend.md` — local-first + Svelte 5

**infra**
- `Makefile` — dev, install, build, test
- `scripts/dev.py` — sobe backend + frontend, gera logs prefixados
- `.gitignore` — node_modules, dist, .venv, vtt.db, assets

---

## [v0.0.1] — 2026-12-18 (inicial)

### `b56ef82` — Gitignore pessoal

- Adiciona `a_most_potent_brew/`, `aventuras prontas/`, `tinta-vermelha-aventura-dnd.pdf` ao `.gitignore`

### `b56ef82` — PID-based shutdown

- `scripts/dev.py` salva PID em `.vtt-dev-pids`
- `make stop` lê o PID e mata árvore de processos
- Ctrl+C limpa tudo via `finally` + `unload_pid()`

### `7105131` — Ícones Lucide (20px padrão) + Raccoon VTT doc

- Substitui emojis por ícones Lucide
- Tokens CSS: `--vtt-icon-xs/sm/md/lg` (14/16/20/24px)
- Atualiza pesquisa com referência Raccoon VTT (mobile-first, dark mode, fog/vision)

---

## Links úteis

- [ADR 0001 — Arquitetura Modular](docs/adr/0001-arquitetura-modular.md)
- [ADR 0002 — Deploy e Frontend](docs/adr/0002-deploy-e-frontend.md)
- [ARCHITECTURE.md — API de código](docs/ARCHITECTURE.md)
- [DEVELOPMENT.md — Fluxo de dev](docs/DEVELOPMENT.md)