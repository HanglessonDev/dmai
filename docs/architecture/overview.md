# Visão Geral da Arquitetura

## Arquitetura

O Caverna VTT é um VTT auto-hospedado escrito em **FastAPI + Python 3.13**. A arquitetura é **monolítica modular** (ADR 0001): módulos internos com fronteiras claras, que podem ser ativados/desativados via configuração.

- **Backend:** `backend/app/` — FastAPI, WebSocket, dispatcher de eventos
- **Frontend:** `frontend/src/` — Svelte 5 + Tailwind (design system "Caverna")
- **CLI/dmai:** `backend/dmai/` — extração de PDF, limpeza de texto (módulo `ai_gm`)

## Fluxo de dados típico

1. **Cliente** → WebSocket envia `{"type": "dice.roll", "request_id": "c-1", "expr": "2d6+1"}`
2. **Backend** → `dispatcher.dispatch("dice.roll", ...)`
3. **Handler do módulo dice** → valida guardas, chama o astragal, persiste em SQLite
4. **Broadcast** → todos recebem `dice.result` com o mesmo record (fonte de verdade)
5. **Erro** → só quem pediu recebe `dice.error` (sem broadcast, sem persistir)

## Tecnologias

| Camada | Tecnologia |
|--------|------------|
| Backend | Python 3.13, FastAPI, aiosqlite |
| WebSocket | Custom Hub + Event Dispatcher |
| Frontend | Svelte 5, Vite, Tailwind |
| Auth | JWT + HttpOnly Secure Cookies |
| Deploy | uv + uvicorn + Docker |

## Referências

- [ADR 0001 - Arquitetura Modular](adr/0001-arquitetura-modular.md)
- [ADR 0002 - Deploy e Frontend](adr/0002-deploy-e-frontend.md)