# ADR 0001 — Arquitetura modular interna (monólito modular com registry)

- **Status:** Aceito
- **Data:** 2026-12-18
- **Contexto de origem:** pesquisa de VTTs (`docs/pesquisa-vtt-open-source.md`) e mapa de leitura (`docs/mapa-de-leitura-vtt.md`)

## Contexto

O projeto é um VTT próprio, com backend FastAPI + Python. A modularidade desejada **não é um ecossistema de mods de terceiros**: é uma **filosofia de desenvolvimento** — o produto é composto de módulos internos com fronteiras claras, que podem ser **ativados ou desativados** por configuração.

Precedentes estudados no código (clones em `F:\GitHub\Python\vtt-study`):

- **CozyVTT** — `InstalledGameSystem`: definição JSON + checksum + `previousDefinition` + flag `enabled`. Regra explícita: **desabilitar, nunca deletar** (campanhas/personagens existentes continuam válidos). Built-ins nunca são importados/atualizados/removidos.
- **PlanarAlly** — mods externos com `mod.toml` (tag, versão, `modApi`, faixas de dependência), zip com pasta nomeada por hash, `mod-api` (biblioteca TS para mods) e modo dev.
- **Foundry VTT** — três camadas: core (engine) / game system (regras) / modules (extensões); core fechado, ecossistema aberto.

## Decisão

1. **Monólito modular.** Módulos são pacotes Python internos (ex.: `modules/initiative/`), não microserviços.
2. **Contrato `Module`** com manifesto declarativo:
   - `name`, `version`
   - `depends_on: tuple[str, ...]` e `provides: tuple[str, ...]` (capacidades)
   - `register(app: FastAPI) -> None` (rotas, eventos WS, settings)
   - `ui_slots() -> dict[str, str]` (pontos de extensão no cliente)
3. **Registry com descoberta estática** e registro condicional por config (`enabled_modules`). **Sem carregamento dinâmico** (importlib em runtime, zip, sandbox) — isso é problema de mod externo e fica para a fase 3.
4. **Módulo é dono das próprias tabelas e migrações.** O core não conhece tabela de módulo.
5. **Desativar = não montar** rotas/eventos/UI. **Dados ficam intactos** (nunca deletar) — a lição do CozyVTT.
6. **Fronteira de import:** fora do registry, o core não importa `modules.*`; módulos conversam com o core por interfaces do core e entre si por capacidades declaradas (`provides`/`depends_on`) e eventos — nunca por `import` cruzado.
7. **`enabled` vive na config do servidor** na v1. Por campanha (no banco) fica para quando existir multi-campanha.
8. **Dispatcher de eventos WS em tabela** (registro), não cadeia de `if` — ponto de extensão natural dos módulos (o `handle()` do `st_vtt` é o anti-exemplo).

## Alternativas rejeitadas

| Alternativa | Por que foi rejeitada |
|---|---|
| **Microserviços por módulo** | Custo operacional (deploy, latência, consistência) desproporcional. VTT é stateful, de baixa escala e um único operador. |
| **Mods externos de terceiros desde o início** (modelo Foundry/PA) | Contrato de API eterno, modelo de confiança (mod roda com privilégio total), resolução de dependências. Sem audiência, o custo supera o benefício. |
| **Carregamento dinâmico / sandbox** | Mesma razão acima; vira o problema de mod externo antes de existir produto. |
| **Feature flags ad-hoc** (`if config.enable_x` espalhado pelo código) | Não cria fronteira nem contrato; vira débito e dificulta testar combinações. |
| **Pacotes de conteúdo como primeira camada** (CozyVTT) | Adiado, não rejeitado: é a fase 2, quando existir um 2º sistema de jogo. A camada de módulos internos é pré-requisito dela. |

## Consequências

**Positivas**

- Core pequeno e estável; regras de jogo e features não contaminam o motor.
- O `dmai` entra como módulo (`modules/ai_gm`) — liga/desliga por config sem tocar no core.
- Desligar uma feature é uma linha de configuração; os dados sobrevivem.
- Caminho aberto para pacotes de conteúdo (fase 2) e mods externos (fase 3) **sem reescrever** o contrato.

**Negativas**

- Superfície de teste combinatória → **mitigação:** matriz mínima (cada módulo sozinho; tudo ligado; tudo desligado; dependência faltando = erro de boot).
- Disciplina de fronteira depende de ferramenta → **mitigação:** `import-linter` (camadas `core → registry → modules`, e `modules → core` apenas pelas interfaces).
- Módulo desativado deixa dados "órfãos" (invisíveis) → **aceito** por decisão: dados nunca são destruídos por toggle.

## Regras de implementação (checklist)

- [ ] `modules/<nome>/__init__.py` expõe `module: Module`.
- [ ] Rotas com prefixo `/api/modules/<nome>`; eventos WS registrados no dispatcher.
- [ ] Migrações namespaced por módulo (tabela prefixada ou diretório próprio).
- [ ] `enabled_modules` validado no boot: dependência faltante = erro claro, não falha silenciosa.
- [ ] Teste de fronteira de import no CI.
- [ ] `ui_slots` documentados (sidebar, token menu, dice bar, chat) antes do 1º módulo com UI.

## Fases

1. **Agora:** registry + contrato + um módulo de exemplo (`initiative`) no spike; config `enabled_modules`; testes da matriz.
2. **Com o 2º sistema de jogo:** pacotes de conteúdo — JSON validado por schema + checksum + `enabled` + `previousDefinition` (modelo CozyVTT).
3. **Só com demanda real de comunidade:** mods externos — `mod.toml` + `modApi` versionado + faixas de dependência + zip hash-named (modelo PlanarAlly).

## Referências

- `docs/pesquisa-vtt-open-source.md` — panorama e veredito da pesquisa
- `docs/mapa-de-leitura-vtt.md` — onde ler cada padrão no código
- `F:\GitHub\Python\vtt-study\{st_vtt,PlanarAlly,CozyVTT}` — clones de estudo
