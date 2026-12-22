# Caverna VTT — Documentação

**VTT (Virtual Tabletop) auto-hospedado** construído com FastAPI + Python e Svelte 5.

## Tabela de Conteúdo

### Arquitetura
- [Visão Geral](architecture/overview.md)
- [Core (Auth, Registry, Events)](architecture/core.md)
- [Módulos (Dice, Initiative)](architecture/modules.md)

### Desenvolvimento
- [Guia de Desenvolvimento](development.md)

### Especificações
- [Módulo Dice (specs/0001)](specs/0001-modulo-dice.md)

### ADRs (Decisões Arquiteturais)
- [Índice de ADRs](adr/README.md)

### Pesquisa
- [Índice de Pesquisas](research/README.md)

---

## Quick Start

```bash
make dev          # backend :8000 + frontend :5173
make test         # pytest + vitest
make build        # produção
```

**Abertura:** http://127.0.0.1:8000 (API) | http://localhost:5173 (Web)

## Roadmap

- **v0.1.0:** Fundação (módulos initiative, dice, auth)
- **v0.2.0:** Chat, mapas, tokens
- **v0.3.0:** Sessões multijogador