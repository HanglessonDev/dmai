# ADRs — Architecture Decision Records

Registro das decisões de arquitetura do projeto. Uma decisão por arquivo, imutável depois de aceita (mudanças viram um novo ADR que substitui o anterior).

## Formato

- `NNNN-titulo-curto.md` (numeração sequencial)
- Seções: **Status**, **Contexto**, **Decisão**, **Alternativas rejeitadas**, **Consequências**, **Regras de implementação**, **Referências**
- Status possíveis: `Proposto`, `Aceito`, `Substituído por NNNN`, `Descontinuado`

## Índice

| # | Título | Status |
|---|---|---|
| [0001](0001-arquitetura-modular.md) | Arquitetura modular interna (monólito modular com registry) | Aceito |
| [0002](0002-deploy-e-frontend.md) | Modelo de deploy (local-first + container) e stack do frontend (Svelte 5 + Vite) | Aceito |
