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