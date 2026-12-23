# Caverna VTT — Documentação

**VTT (Virtual Tabletop) auto-hospedado** construído com FastAPI + Python e Svelte 5.

## Tecnologias

| Camada | Tecnologia |
|--------|------------|
| Backend | Python 3.13, FastAPI, aiosqlite |
| WebSocket | Custom Hub + Event Dispatcher |
| Frontend | Svelte 5, Vite, Tailwind |
| Auth | JWT + HttpOnly Secure Cookies |

## Navegar

Este site é **AI-ready** com:
- 🤖 **Dropdown "Use with AI"** em cada página (cópia/link direto)
- 📄 **llms.txt** → índice descoberto por agentes
- 🔗 URLs `.md` para cada página (markdown limpo)
- ⚡ **MCP Server** → agentes consultam docs programaticamente

## Rápido Start

```bash
make dev          # backend :8000 + frontend :5173
make test         # pytest + vitest
make build        # produção
```

**Abertura:** http://127.0.0.1:8000 | http://localhost:5173

## Próximos passos

Ver `docs/specs/0001-modulo-dice.md` para detalhes do módulo dice implementado.

## Documentação

- [Arquitetura](ARCHITECTURE.md) — módulos, core, WebSocket, config, fluxo de dados
- [Desenvolvimento](DEVELOPMENT.md) — pré-requisitos, comandos, variáveis, MCP, testes
- [Roadmap — Agentes](ROADMAP-AGENTES.md) — visão, lacunas, fases F1–F5, critérios de pronto
- [Spec 0001 — Módulo Dice](specs/0001-modulo-dice.md)
- [Spec 0002 — Servidor MCP](specs/0002-servidor-mcp.md)
- [ADR 0001 — Arquitetura Modular](adr/0001-arquitetura-modular.md)
- [ADR 0002 — Deploy e Frontend](adr/0002-deploy-e-frontend.md)