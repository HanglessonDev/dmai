# Changelog

Formato: entrada = SHA curto → data → resumo conciso → arquivos + links.

---

## [Unreleased]

**Próximos passos planejados:**
- Conectar frontend ao backend (WebSocket + rotas reais)
- Fase 1: Registry + módulo `initiative` (já implementado)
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