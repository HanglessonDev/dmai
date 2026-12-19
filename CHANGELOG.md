# Changelog

Cada entrada carrega o SHA curto do commit correspondente (`git show <sha>`).

## 2026-12-18 — Fundação do Caverna VTT (`35904ec`)

- `backend/` passa a ser o projeto Python (uv): FastAPI, registry de módulos com dependências (ADR 0001), hub WebSocket com dispatcher por tabela, módulo `initiative` e 12 testes.
- `frontend/` passa a ser o projeto Node (Svelte 5 + Vite), reaproveitando o design system "Caverna" em CSS puro: canvas com pan/zoom/drag, inspetor, chat, dados e iniciativa.
- Deploy local-first + container (ADR 0002): o mesmo artefato roda no PC do mestre e em VPS; SPA estática servida pelo FastAPI com fallback.
- `make dev` (ou `scripts/dev.py`) sobe backend (:8000) e frontend (:5173) com um comando.
- Docs: pesquisa de VTTs open-source, UI/UX, identidade visual, mapa de leitura e ADRs 0001/0002.
