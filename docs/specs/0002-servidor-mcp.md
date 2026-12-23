# Spec 0002 — Servidor MCP para agentes

**Status:** Implementado (com errata abaixo)
**Errata pós-implementação:** `dice_roll` não expõe `seed`. A spec 0001 reserva seed pra testes/replay e proíbe seed escolhido pelo cliente; copiar a assinatura interna do `DiceService.roll` pra tool foi erro de planejamento desta spec. `visibility` é `Literal["public", "gm_only"]` no schema. As sessões históricas abaixo que mencionam `seed` ficam como registro, não como contrato vigente.
**Autor:** sessão de planejamento
**Data:** 2026-12-22
**Substitui:** nada
**Relacionado:** Spec 0001, ADR 0001, ADR 0002

## Objetivo

O Caverna VTT expõe um servidor MCP Streamable HTTP no backend FastAPI para que agentes externos autenticados consultem e operem dados e iniciativa.

## Como usar esta spec

Executor alvo: modelo fraco. Princípio: 1 sessão = 1 tipo + 1 unidade, no máximo 2 arquivos e cerca de 50 linhas.
Entregue ao executor este cabeçalho, o contrato e uma sessão por vez. Ele executa só a sessão pedida, não antecipa a próxima e não refatora fora do escopo. Se o código divergir do bloco Antes, ele para e reporta em vez de adaptar por conta própria.
Totais: 20 sessões core, 0 opcionais, 344 linhas estimadas.

## Escopo

Entra: dependência `mcp==2.4.1`; módulo `backend/app/modules/mcp/`; endpoint Streamable HTTP em `/mcp/`; autenticação Bearer estática via `VTT_MCP_TOKEN`; tools `dice_roll`, `initiative_list` e `initiative_next`; testes; documentação no README.
Não entra: resources, prompts, outras tools (histórico, verificação, chat, CRUD de iniciativa); OAuth ou UI de tokens; acesso remoto/allowlist de Host/CORS; mudanças no frontend; migração ou persistência nova; transporte `stdio`; ADR (a feature segue o ADR 0001 e é reversível por `VTT_ENABLED_MODULES`).

## Aplicabilidade

| Item | Aplica? | Sessão ou motivo |
| --- | --- | --- |
| Dependência nova | sim | S01 |
| Migração ou dados | não | sem novas tabelas; `dice` e `initiative` mantêm seus stores |
| Auth ou permissão | sim | S05, S06, S16, S17, S18 |
| Validação de entrada | sim | S08, S09, S18 (fórmula/visibilidade delegadas ao `DiceService`; erro vira `ToolError`) |
| Interface pública | sim | S03, S16, S17, S18, S19 |
| Config ou ambiente | sim | S04 (`VTT_MCP_TOKEN`; S19 só documenta) |
| Documentação | sim | S19 (`README.md`; sem ADR) |

## Base verificada no repo

| Fato usado nesta spec | Evidência |
| --- | --- |
| Stack do backend: Python >=3.13, `uv`, FastAPI, pydantic-settings; lockfile em `backend/uv.lock` | `backend/pyproject.toml:1-21`; `README.md:5-15` |
| Comandos de teste: `uv run --directory backend pytest` e `make test` (backend + vitest); baseline local em 2026-12-22: 57 passed no backend e 24 passed no frontend | `Makefile:20-23`; `README.md:76-77`; execução local de `make test` |
| `uv add` aceita `--directory` e resolucao de pacote pelo lockfile | `uv add --help` local em 2026-12-22 |
| Entrypoint: `create_app(settings, registry)` monta `FastAPI`, registra auth, monta registry e depois `mount_frontend`; `default_modules()` hoje retorna `[initiative.module, dice.module]` | `backend/app/main.py:26-27, 74-125` |
| `Settings` usa `env_prefix="VTT_"`, `enabled_modules` padrão `("initiative","dice")` e campos tipados de módulo | `backend/app/config.py:15-39` |
| Contrato de módulo: `Module(name, version, depends_on, provides, register, ui_slots)` e `Registry.mount(app, enabled)` chama `module.register(app)` e preenche `app.state.mounted_modules` | `backend/app/core/registry.py:32-42, 97-104` |
| Padrão de módulo copiado de `dice`: `register(app)` cria serviço e guarda em `app.state.dice`; `module = Module(...)` no `__init__.py` | `backend/app/modules/dice/__init__.py:27-34, 156-163` |
| API pública do dice: `DiceService.roll(formula, *, author=None, visibility="public", seed=None) -> RollEnvelope`; valida visibilidade e fórmula e persiste via `RollStore` | `backend/app/modules/dice/service.py:49-102`; `backend/app/modules/dice/models.py:47-61` |
| Erro de domínio do dice: `DiceError(code, message, position)` com `to_payload()` e códigos `invalid_formula`, `invalid_visibility`, `too_many_dice` | `backend/app/modules/dice/models.py:12-37` |
| Estado da iniciativa: `app.state.initiative` é `InitiativeState` com `list() -> list[Entry]` (ordenado por `value` desc), atributo `turn`, `next_turn() -> int | None` (cicla ou zera em lista vazia) | `backend/app/modules/initiative/__init__.py:16-60` |
| Fixture de teste `make_dice_app(**overrides)` aceita `Settings` com SQLite em `tmp_path`, `frontend_dist` falso e overrides como `enabled_modules` e `mcp_token` | `backend/tests/conftest.py:9-24` |
| Padrão de teste REST/health: `TestClient(make_dice_app())`, `client.post/get`, sem contexto para rotas comuns | `backend/tests/test_app.py:4-38` |
| Padrão de teste async no backend: `asyncio.run(scenario())` (pytest sem plugin async) | `backend/tests/test_dice_store.py:42`; `backend/tests/test_dice_architecture.py:107` |
| Convenção de spec: `# Spec NNNN — Título` + Status/Autor/Data/Substitui/Relacionado | `docs/specs/0001-modulo-dice.md:1-7` |
| Documentação de config: tabela `VTT_*` e seções de uso no README; ADR só para decisão de arquitetura | `README.md:89-97`; `docs/adr/README.md:1-16` |

**Evidência externa (consultada em 2026-12-22; nenhuma API abaixo vem de memória de treinamento)**

- **Pacote:** `mcp==2.4.1` (PyPI JSON em `https://pypi.org/pypi/mcp/json`; `requires_python >=3.11`; documentação v2 em `https://py.sdk.modelcontextprotocol.io/`; fonte fixada na tag `https://github.com/modelcontextprotocol/python-sdk/tree/v2.4.1`).
- **Imports confirmados na v2.4.1:** `from mcp.server import MCPServer`; `from mcp.server.auth.provider import AccessToken, TokenVerifier`; `from mcp.server.auth.settings import AuthSettings`; `from mcp.server.mcpserver.exceptions import ToolError`; `from mcp import Client` (testes em memória). Fontes: `src/mcp/server/__init__.py`, `src/mcp/server/auth/provider.py`, `src/mcp/server/auth/settings.py`, `src/mcp/server/mcpserver/exceptions.py`, `src/mcp/client/__init__.py` na tag v2.4.1.
- **`MCPServer`:** construtor em `src/mcp/server/mcpserver/server.py:231-259` aceita `name` posicional e keywords `version`, `instructions`, `token_verifier`, `auth`; exige `auth` e exatamente um de `token_verifier`/`auth_server_provider` (ValueError caso contrário, linhas 330-335). `add_tool(fn, ...)` em linhas 682-713 registra função síncrona ou assíncrona, inclusive bound method. `streamable_http_app(streamable_http_path="/mcp", json_response=False, ...) -> Starlette` em linhas 1370-1403. Propriedade `session_manager` em linhas 399-409 só existe depois de chamar `streamable_http_app()`.
- **Lifespan e montagem (exemplo oficial):** `https://py.sdk.modelcontextprotocol.io/run/asgi/` e `docs/run/asgi.md` na tag v2.4.1 exigem que o app hospedeiro entre `mcp.session_manager.run()` no próprio lifespan, pois o lifespan do app montado não roda; `docs_src/asgi/tutorial004.py` mostra `Mount("/notes", app=mcp.streamable_http_app(streamable_http_path="/"))` com cliente conectando em `/notes/`. Exemplo oficial reduzido:
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from mcp.server import MCPServer

mcp = MCPServer("Notes")

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield

app = FastAPI(lifespan=lifespan)
app.mount("/", mcp.streamable_http_app())
```
- **Autenticação Bearer (exemplo oficial):** `https://py.sdk.modelcontextprotocol.io/run/authorization/` e `docs_src/authorization/tutorial001.py` na tag v2.4.1 definem `TokenVerifier.verify_token(token: str) -> AccessToken | None`, `AccessToken(token=..., client_id=..., scopes=[...])` e `AuthSettings(issuer_url=AnyHttpUrl(...), resource_server_url=AnyHttpUrl(...), required_scopes=[...], validate_token_resource=True|False)`. O SDK instala middleware Bearer em cada request HTTP; sem token/inválido responde 401 sem executar tool; `validate_token_resource=False` desliga a checagem do campo `resource`.
- **Erros de tool (exemplo oficial):** `https://py.sdk.modelcontextprotocol.io/servers/handling-errors/` e `docs/servers/handling-errors.md` na tag v2.4.1: levantar `ToolError` faz o cliente receber `is_error=True`, `content` de texto `Error executing tool <nome>: <mensagem>` e `structured_content=None`; exceção não tratada vira crash sanitizado.
- **Testes em memória (exemplo oficial):** `https://py.sdk.modelcontextprotocol.io/get-started/testing/` e `docs/get-started/testing.md` na tag v2.4.1: `async with Client(mcp) as client: await client.list_tools(); await client.call_tool("add", {"a": 1, "b": 2})`; o `Client` em memória ignora HTTP e autorização. `docs/client/index.md` na tag v2.4.1 confirma `ListToolsResult.tools` com `tool.name`, `CallToolResult.is_error` e `structured_content`.
- **Saída estruturada:** `https://py.sdk.modelcontextprotocol.io/servers/structured-output/` e `docs/servers/structured-output.md` na tag v2.4.1: retorno de `BaseModel` (ex.: `RollEnvelope`) preenche `content`, `structured_content` e gera `output_schema`; retorno `dict` também vira `structured_content`.
- **Montagem na versão do stack:** verificação local em 2026-12-22 com Starlette do `backend/.venv`: `app.mount("/mcp", subapp_com_rota_"/")` respondeu 200 em `POST /mcp/` e 405 em `POST /mcp`; por isso o endpoint público é `/mcp/`.
- **Comportamento HTTP verificado localmente (2026-12-22, venv temporário fora do repo com `mcp==2.4.1`, `fastapi==0.168.3`, `httpx==0.29.0`):** `POST /mcp/` sem `Authorization` ou com Bearer errado → HTTP 401 com JSON `{"error": "invalid_token", "error_description": "Authentication required"}`; Bearer correto → HTTP 200 no `initialize` com header `Mcp-Session-Id` e `result.serverInfo.name == "caverna-vtt"`; servidor com token configurado vazio rejeita qualquer Bearer (401). `TestClient(app, base_url="http://localhost:8000")` (ou `127.0.0.1`) é obrigatório nos testes HTTP: com o Host padrão `testserver`, a requisição autenticada recebe 421 `Invalid Host header` (a allowlist de Host é checada depois da autenticação). `Client(server)` em memória executa tools sem HTTP e sem token. O `session_manager.run()` aceita ser entrado uma única vez por instância de servidor: crie app novo por teste.
- **`add_tool`, schemas e erros verificados localmente na mesma venv:** `server.add_tool(bound_method, name=..., description=...)` com método `async def` gera `inputSchema` com defaults (`author`, `visibility`, `seed`) e `outputSchema` do modelo Pydantic; método sem parâmetros gera `{"type": "object", "properties": {}}`. `ToolError("invalid_formula: ...")` produz `isError=true`, texto `Error executing tool dice_roll: invalid_formula: ...` e sem `structuredContent`; argumento obrigatório ausente também retorna `isError=true` sem executar o método. Retorno `BaseModel` vira `structuredContent`; retorno `dict` também.
- **`uv add` verificado em cópia temporária em 2026-12-22:** `uv add --directory backend "mcp==2.4.1"` grava `"mcp==2.4.1"` em `backend/pyproject.toml` (ordem alfabética) e `name = "mcp"`, `version = "2.4.1"` em `backend/uv.lock`.

## Decisões fechadas

O executor não reabre estas decisões.

| Decisão | Escolha | Motivo |
| --- | --- | --- |
| Transporte e direção | App expõe servidor MCP Streamable HTTP montado no FastAPI em `/mcp/` | escolha do usuário (1A) |
| SDK e versão | `mcp==2.4.1`, import `MCPServer` (v2), pin exato no `uv.lock` | API confirmada na tag v2.4.1; major 2 pode mudar API |
| Autenticação | Header `Authorization: Bearer <token>` comparado em tempo constante com `VTT_MCP_TOKEN`; token válido = papel GM; vazio/inválido = HTTP 401 | decisão delegada pelo usuário (2); sem OAuth/UI; fail-closed |
| Papel do agente | Todo agente autenticado tem papel GM, inclusive `visibility="gm_only"` em `dice_roll` | única credencial da fase 1 é o token estático de GM |
| Tools da fase 1 | exatamente `dice_roll`, `initiative_list`, `initiative_next`; sem resources/prompts | escopo aceito pelo usuário; cabe no teto de 20 sessões |
| Arquivo do módulo | `backend/app/modules/mcp/` com `__init__.py` (`Module` + `register`), `auth.py`, `server.py`, `tools.py` | padrão de módulo do repo |
| Acoplagem | `mcp` depende de `dice` e `initiative`; `app.state.mcp` e `app.state.mcp_session_manager` | garante `app.state.dice` e `app.state.initiative` prontos antes de montar |
| Enabled por padrão | `Settings.enabled_modules = ("initiative","dice","mcp")` e `default_modules()` inclui `mcp.module` | feature ativa no app atual; reversível removendo de `VTT_ENABLED_MODULES` |
| Erros de tool | `DiceError` vira `ToolError` com texto `"{code}: {message}"` | SDK devolve `is_error=True` legível ao agente |
| Respostas HTTP | `streamable_http_path="/"` + `json_response=True`, montado com prefixo `/mcp` | endpoint `/mcp/`; respostas JSON evitam SSE em tool calls |
| Segurança de transporte | allowlist padrão do SDK (Host/Origin localhost) | fase 1 local-first; acesso remoto fica na fase 2 |
| Frontend e dados | nenhuma alteração em frontend, SQLite ou tabelas | só exposição MCP |
| Documentação | apenas `README.md` (config e uso); sem ADR | feature segue ADR 0001 e é reversível |

## Contrato

**Endpoint HTTP**

- URL base local: `http://127.0.0.1:8000/mcp/` (barra final obrigatória; `/mcp` não é o endpoint).
- Transporte MCP Streamable HTTP com `json_response=True`; métodos usados pelo SDK: `POST` para mensagens, `GET` para stream, `DELETE` para encerrar sessão. Rotas MCP existem apenas com o módulo `mcp` habilitado.
- Autenticação: toda requisição precisa de `Authorization: Bearer <VTT_MCP_TOKEN>`. Se `VTT_MCP_TOKEN` estiver vazio no servidor, nenhum token é aceito. Token ausente, vazio ou diferente → HTTP 401, sem executar tool. Token correto → identidade `AccessToken(token=<token>, client_id="mcp-agent", scopes=["gm"])`, papel GM.
- Fora de localhost (Host/Origin não permitidos pelo SDK) → HTTP 421/403 do transporte; fase 2 cuida disso.
- Configuração: `VTT_MCP_TOKEN: str = ""` (env `VTT_MCP_TOKEN`); `VTT_ENABLED_MODULES` padrão `initiative,dice,mcp`. Sem token configurado o servidor sobe normal e o endpoint existe, mas responde 401 em tudo.
- `list_tools` retorna os nomes `dice_roll`, `initiative_list`, `initiative_next` (ordem de registro; clientes não dependem da ordem).

**Tool `dice_roll`**

- Entrada (`inputSchema` gerado do método):
  - `formula: str` obrigatório; não vazio; sintaxe/limites validados por `DiceService.roll` (`backend/app/modules/dice/service.py:49-102`).
  - `author: str = "MCP"`; se vazio após trim vira `"Jogador"` pela regra `sanitize_author` existente.
  - `visibility: "public" | "gm_only" = "public"`.
  - ~~`seed: str | None = None`~~ removido na errata: seed nunca vem do cliente MCP.
- Exemplo de chamada: `{"formula": "4d6kh3+1", "author": "Agente", "visibility": "public"}`.
- Saída: `RollEnvelope` como `structured_content` (e JSON em `content`) com os campos de `backend/app/modules/dice/models.py:47-61`: `id`, `created_at`, `author`, `visibility`, `formula`, `counters`, `outcomes`, `summary`, `dice`, `seed`, `generator`, `library_version`, `packs`, `record`.
- Invariante: resultado decidido e persistido pelo servidor no store do módulo `dice`; mesma validação e histórico da rota REST.
- Erro esperado: qualquer `DiceError` (fórmula inválida, visibilidade inválida, muitos dados, expressão longa, registro grande) vira `ToolError("{code}: {message}")`; cliente recebe `is_error=True` e mensagem `Error executing tool dice_roll: <code>: <message>`. Exemplo inválido: `{"formula": "1d0"}` → `invalid_formula: a die needs at least 1 side, got d0`.
- Erro de schema (campo faltando/tipo errado): validação do SDK retorna `is_error=True` sem executar `DiceService.roll`.

**Tool `initiative_list`**

- Entrada: nenhum argumento (`inputSchema` objeto vazio).
- Saída: objeto JSON `{"turn": int, "entries": [{"id": int, "name": str, "value": int}, ...]}`; `entries` ordenado por `value` desc igual a `InitiativeState.list()`. Exemplo com dois combatentes: `{"turn": 0, "entries": [{"id": 2, "name": "Alaric", "value": 19}, {"id": 1, "name": "Goblin", "value": 12}]}`. Lista vazia: `{"turn": 0, "entries": []}`.
- Efeito colateral: nenhum. Erros de domínio: nenhum; estado é em memória em `app.state.initiative`.

**Tool `initiative_next`**

- Entrada: nenhum argumento.
- Saída: `{"turn": int | None}`. Lista vazia → `{"turn": None}` e `turn` interno fica 0. Com N entradas → `{"turn": (turn + 1) % N}` usando a ordem ordenada de `initiative_list`.
- Ejemplo: com 2 entradas e turn 0 → `{"turn": 1}`; chamada seguinte → `{"turn": 0}`.
- Erros de domínio: nenhum.

**Geral**

- Nenhuma tool altera autenticação, frontend ou banco fora do `DiceService.roll` já persistido.
- O servidor MCP não usa `get_access_token` dentro das tools porque toda requisição autenticada já é GM; a barreira de auth fica no transporte Bearer do SDK.
- Fora do escopo: `tools/list` paginado, resources, prompts, SSE de notificações e `stateless_http`.

## Inventário de unidades

| Unidade | Tipo | Sessão |
| --- | --- | --- |
| Adicionar dependência `mcp==2.4.1` | dependencia | S01 |
| Atualizar teste de módulos habilitados para incluir `mcp` | teste | S02 |
| Ligar módulo `mcp` ao `create_app` com esqueleto e lifespan | wiring | S03 |
| Configurar `VTT_MCP_TOKEN` e habilitar `mcp` por padrão | config | S04 |
| Testar verificação do token Bearer | teste | S05 |
| Implementar `StaticTokenVerifier` | logica | S06 |
| Criar esqueleto de `VttTools.dice_roll` | esqueleto | S07 |
| Testar `dice_roll` | teste | S08 |
| Implementar `VttTools.dice_roll` | logica | S09 |
| Criar esqueleto de `VttTools.initiative_list` | esqueleto | S10 |
| Testar `initiative_list` | teste | S11 |
| Implementar `VttTools.initiative_list` | logica | S12 |
| Criar esqueleto de `VttTools.initiative_next` | esqueleto | S13 |
| Testar `initiative_next` | teste | S14 |
| Implementar `VttTools.initiative_next` | logica | S15 |
| Implementar fábrica `build_server` | wiring | S16 |
| Implementar `register(app)` do módulo MCP | wiring | S17 |
| Testar endpoint MCP e tools em memória | teste | S18 |
| Documentar MCP no README | docs | S19 |
| Verificar suíte completa | verificacao | S20 |

## Sessões

| Sessão | Tipo | Foco | Arquivos tocados | Linhas ~ | Depende de |
| --- | --- | --- | --- | --- | --- |
| S01 | dependencia | Adicionar dependência `mcp==2.4.1` | `backend/pyproject.toml`, `backend/uv.lock` | 1 | nenhuma |
| S02 | teste | Atualizar teste de módulos habilitados para incluir `mcp` | `backend/tests/test_app.py` | 1 | nenhuma |
| S03 | wiring | Ligar módulo `mcp` ao `create_app` com esqueleto e lifespan | `backend/app/modules/mcp/__init__.py`, `backend/app/main.py` | 40 | S02 |
| S04 | config | Configurar `VTT_MCP_TOKEN` e habilitar `mcp` por padrão | `backend/app/config.py` | 7 | S03 |
| S05 | teste | Testar verificação do token Bearer | `backend/tests/test_mcp_auth.py` | 23 | S03 |
| S06 | logica | Implementar `StaticTokenVerifier` | `backend/app/modules/mcp/auth.py` | 20 | S05 |
| S07 | esqueleto | Criar esqueleto de `VttTools.dice_roll` | `backend/app/modules/mcp/tools.py` | 24 | S01, S03 |
| S08 | teste | Testar `dice_roll` | `backend/tests/test_mcp_tools.py` | 29 | S07 |
| S09 | logica | Implementar `VttTools.dice_roll` | `backend/app/modules/mcp/tools.py` | 10 | S08 |
| S10 | esqueleto | Criar esqueleto de `VttTools.initiative_list` | `backend/app/modules/mcp/tools.py` | 5 | S09 |
| S11 | teste | Testar `initiative_list` | `backend/tests/test_mcp_tools.py` | 21 | S10 |
| S12 | logica | Implementar `VttTools.initiative_list` | `backend/app/modules/mcp/tools.py` | 5 | S11 |
| S13 | esqueleto | Criar esqueleto de `VttTools.initiative_next` | `backend/app/modules/mcp/tools.py` | 5 | S12 |
| S14 | teste | Testar `initiative_next` | `backend/tests/test_mcp_tools.py` | 22 | S13 |
| S15 | logica | Implementar `VttTools.initiative_next` | `backend/app/modules/mcp/tools.py` | 1 | S14 |
| S16 | wiring | Implementar fábrica `build_server` | `backend/app/modules/mcp/server.py` | 44 | S06, S15 |
| S17 | wiring | Implementar `register(app)` do módulo MCP | `backend/app/modules/mcp/__init__.py` | 14 | S03, S04, S16 |
| S18 | teste | Testar endpoint MCP e tools em memória | `backend/tests/test_mcp_app.py` | 53 | S17 |
| S19 | docs | Documentar MCP no README | `README.md` | 19 | S17 |
| S20 | verificacao | Verificar suíte completa | nenhum | 0 | S18, S19 |

Ordem de execução: S01, S02, S03, S04, S05, S06, S07, S08, S09, S10, S11, S12, S13, S14, S15, S16, S17, S18, S19, S20 porque dependências, config, auth, esqueletos, testes vermelhos, lógica, fiação, integração, docs e verificação seguem essa ordem.

## Sessões detalhadas

Convenção de linhas: arquivo novo conta todas as linhas do bloco; edição conta as linhas do bloco Depois. Não antecipe sessões; rode só o comando de verificação da sessão atual.

### S01 — dependência: `mcp==2.4.1`

- **Tipo:** dependencia
- **Objetivo:** Adicionar a dependência `mcp` fixada em `2.4.1` no projeto backend, com lockfile atualizado.
- **Depende de:** nenhuma
- **Arquivos:** `backend/pyproject.toml`, `backend/uv.lock`
- **Linhas estimadas:** 1
- **Estado ao final:** `mcp==2.4.1` em `dependencies` e resolvido no lockfile; nenhum código de aplicação alterado.
- **Pare se:** `uv add` resolver versão diferente de `2.4.1` ou falhar por rede; não edite `uv.lock` à mão.
- **Mudança:** execute do diretório raiz do repo:
```bash
uv add --directory backend "mcp==2.4.1"
```
Resultado esperado em `backend/pyproject.toml`: linha `"mcp==2.4.1",` em `dependencies`, entre `"fastapi>=0.168.3"` e `"pydantic-settings>=2.16.4"`.
- **Comando de verificação:** `uv run --directory backend python -c "from importlib.metadata import version; from mcp.server import MCPServer; print(version('mcp'), MCPServer.__name__)"`
- **Saída esperada:** `2.4.1 MCPServer` e exit code 0.
- **Critério de aceite:** `backend/pyproject.toml` contém `"mcp==2.4.1"`; `backend/uv.lock` contém `name = "mcp"` com `version = "2.4.1"`; o comando de verificação imprime `2.4.1 MCPServer`.

### S02 — teste: módulos habilitados incluem `mcp`

- **Tipo:** teste
- **Objetivo:** Atualizar a expectativa de `/api/health` para incluir o módulo `mcp` (teste vermelho proposital).
- **Depende de:** nenhuma
- **Arquivos:** `backend/tests/test_app.py`
- **Linhas estimadas:** 1
- **Estado ao final:** teste atualizado e falhando porque o app ainda não habilita `mcp`.
- **Pare se:** a linha Antes não existir exatamente uma vez em `tests/test_app.py`.
- **Mudança:** edite `backend/tests/test_app.py` (âncora `assert body["modules"] == ["initiative", "dice"]`).

Antes:
```python
    assert body["modules"] == ["initiative", "dice"]
```

Depois:
```python
    assert body["modules"] == ["initiative", "dice", "mcp"]
```

- **Comando de verificação:** `uv run --directory backend pytest tests/test_app.py::test_health_reports_enabled_modules -q`
- **Saída esperada:** `1 failed` com `AssertionError` comparando `['initiative', 'dice']` com `['initiative', 'dice', 'mcp']`; exit code diferente de 0.
- **Critério de aceite:** o único arquivo alterado é `backend/tests/test_app.py`; o teste falha exatamente porque `mcp` ainda não aparece em `modules`.

### S03 — wiring: pacote `mcp` e lifespan no `create_app`

- **Tipo:** wiring
- **Objetivo:** Criar o pacote `backend/app/modules/mcp/` com o `Module` declarativo (register ainda sem efeito) e ligá-lo a `default_modules()` e ao lifespan de `create_app`.
- **Depende de:** S02
- **Arquivos:** `backend/app/modules/mcp/__init__.py` (novo), `backend/app/main.py` (editar)
- **Linhas estimadas:** 40
- **Estado ao final:** pacote `mcp` importável, registrado no registry e listado em `default_modules()`; `create_app` usa lifespan que roda `app.state.mcp_session_manager.run()` se o atributo existir; `Settings.enabled_modules` ainda não inclui `mcp` (S04), então `test_health_reports_enabled_modules` continua vermelho.
- **Pare se:** qualquer âncora de `main.py` não ocorrer exatamente uma vez; não altere `mount_frontend`, `/api/health`, `/api/config`, o WebSocket nem a linha final `app = create_app()`.
- **Mudança:**

Arquivo novo `backend/app/modules/mcp/__init__.py`:
```python
"""Módulo MCP: expõe tools do Caverna VTT via Streamable HTTP."""

from __future__ import annotations

from fastapi import FastAPI

from app.core.registry import Module


def register(app: FastAPI) -> None:
    return None


module = Module(
    name="mcp",
    version="0.1.0",
    depends_on=("dice", "initiative"),
    provides=("mcp",),
    register=register,
)
```

Edite `backend/app/main.py` com as quatro âncoras abaixo, nesta ordem.

1. Âncora `import json` / `import logging` / `from pathlib import Path`:

Antes:
```python
import json
import logging
from pathlib import Path
```

Depois:
```python
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
```

2. Âncora `from app.modules import dice, initiative`:

Antes:
```python
from app.modules import dice, initiative
```

Depois:
```python
from app.modules import dice, initiative, mcp
```

3. Âncora `def default_modules():`:

Antes:
```python
def default_modules():
    return [initiative.module, dice.module]
```

Depois:
```python
def default_modules():
    return [initiative.module, dice.module, mcp.module]
```

4. Âncora da assinatura de `create_app` até a linha que cria `app`:

Antes:
```python
def create_app(settings: Settings | None = None, registry: Registry | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Caverna VTT", version="0.1.0")
```

Depois:
```python
def create_app(settings: Settings | None = None, registry: Registry | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        manager = getattr(app.state, "mcp_session_manager", None)
        if manager is None:
            yield
            return
        async with manager.run():
            yield

    app = FastAPI(title="Caverna VTT", version="0.1.0", lifespan=lifespan)
```

- **Comando de verificação:** `uv run --directory backend python -c "from app.main import default_modules; names = [module.name for module in default_modules()]; print(names); assert names == ['initiative', 'dice', 'mcp']"`
- **Saída esperada:** `['initiative', 'dice', 'mcp']` e exit code 0.
- **Critério de aceite:** `backend/app/modules/mcp/__init__.py` existe com `module = Module(name="mcp", depends_on=("dice", "initiative"), provides=("mcp",), register=register)` e `register` sem efeito; `main.py` importa `mcp`, inclui `mcp.module` em `default_modules()` e passa `lifespan=lifespan` a `FastAPI`; o comando imprime a lista esperada.

### S04 — config: `VTT_MCP_TOKEN` e `mcp` habilitado por padrão

- **Tipo:** config
- **Objetivo:** Adicionar `mcp_token: str = ""` a `Settings` e incluir `"mcp"` no padrão de `enabled_modules`.
- **Depende de:** S03
- **Arquivos:** `backend/app/config.py`
- **Linhas estimadas:** 7
- **Estado ao final:** `Settings()` tem `enabled_modules == ("initiative", "dice", "mcp")` e `mcp_token == ""`; o app padrão monta `mcp`; o teste de S02 fica verde.
- **Pare se:** a âncora de `enabled_modules` não existir exatamente uma vez; não mexa em `dice_*`, `database_url`, `frontend_dist`, `assets_dir`, `max_connections` nem no validador `_split_modules`.
- **Mudança:** edite `backend/app/config.py` (âncora do bloco `enabled_modules` até a linha `# Módulo dice (spec 0001, §6.8)`).

Antes:
```python
    # Módulos internos ativos (ADR 0001). Aceita lista ou "a,b".
    enabled_modules: tuple[str, ...] = ("initiative", "dice")

    # Módulo dice (spec 0001, §6.8)
```

Depois:
```python
    # Módulos internos ativos (ADR 0001). Aceita lista ou "a,b".
    enabled_modules: tuple[str, ...] = ("initiative", "dice", "mcp")

    # Servidor MCP (fase 1): token Bearer estático; vazio rejeita tudo.
    mcp_token: str = ""

    # Módulo dice (spec 0001, §6.8)
```

- **Comando de verificação:** `uv run --directory backend pytest tests/test_app.py -q`
- **Saída esperada:** `6 passed` e exit code 0 (o aviso de depreciação do `TestClient` não conta como falha).
- **Critério de aceite:** `tests/test_app.py` passa inteiro; uma instância `Settings(frontend_dist="__missing_dist__", database_url="memory://")` tem `enabled_modules == ("initiative", "dice", "mcp")` e `mcp_token == ""`.

### S05 — teste: verificação do token Bearer (vermelho)

- **Tipo:** teste
- **Objetivo:** Criar os testes do `StaticTokenVerifier` antes da implementação.
- **Depende de:** S03
- **Arquivos:** `backend/tests/test_mcp_auth.py` (novo)
- **Linhas estimadas:** 23
- **Estado ao final:** arquivo de teste criado; a coleta falha porque `app.modules.mcp.auth` ainda não existe (S06).
- **Pare se:** o arquivo `tests/test_mcp_auth.py` já existir; nesta sessão não crie `auth.py`.
- **Mudança:** arquivo novo `backend/tests/test_mcp_auth.py`:
```python
import asyncio

from app.modules.mcp.auth import StaticTokenVerifier


def test_valid_token_returns_gm_access_token():
    access = asyncio.run(StaticTokenVerifier("segredo").verify_token("segredo"))
    assert access is not None
    assert access.token == "segredo"
    assert access.client_id == "mcp-agent"
    assert access.scopes == ["gm"]


def test_wrong_token_is_rejected():
    verifier = StaticTokenVerifier("segredo")
    assert asyncio.run(verifier.verify_token("errado")) is None
    assert asyncio.run(verifier.verify_token("sénha")) is None


def test_empty_configured_token_rejects_every_token():
    verifier = StaticTokenVerifier("")
    assert asyncio.run(verifier.verify_token("")) is None
    assert asyncio.run(verifier.verify_token("qualquer")) is None
```
- **Comando de verificação:** `uv run --directory backend pytest tests/test_mcp_auth.py -q`
- **Saída esperada:** coleta com erro (`1 error`) contendo `ModuleNotFoundError: No module named 'app.modules.mcp.auth'`; exit code diferente de 0.
- **Critério de aceite:** o arquivo contém exatamente os 3 testes acima; a falha é a importação ausente de `app.modules.mcp.auth`, não erro de sintaxe; nenhum outro arquivo alterado.

### S06 — lógica: `StaticTokenVerifier`

- **Tipo:** logica
- **Objetivo:** Implementar o `TokenVerifier` de token estático com comparação em tempo constante e negação quando o token configurado é vazio.
- **Depende de:** S05
- **Arquivos:** `backend/app/modules/mcp/auth.py` (novo)
- **Linhas estimadas:** 20
- **Estado ao final:** `StaticTokenVerifier` implementado; os 3 testes de S05 passam.
- **Pare se:** `from mcp.server.auth.provider import AccessToken, TokenVerifier` falhar (confira S01 antes de continuar); não altere `tests/test_mcp_auth.py`.
- **Mudança:** arquivo novo `backend/app/modules/mcp/auth.py`:
```python
"""Verificador de token estático do servidor MCP."""

from __future__ import annotations

import hmac

from mcp.server.auth.provider import AccessToken, TokenVerifier


class StaticTokenVerifier(TokenVerifier):
    def __init__(self, token: str) -> None:
        self._token = token

    async def verify_token(self, token: str) -> AccessToken | None:
        expected = self._token
        if not expected:
            return None
        if not hmac.compare_digest(token.encode("utf-8"), expected.encode("utf-8")):
            return None
        return AccessToken(token=token, client_id="mcp-agent", scopes=["gm"])
```
- **Comando de verificação:** `uv run --directory backend pytest tests/test_mcp_auth.py -q`
- **Saída esperada:** `3 passed` e exit code 0.
- **Critério de aceite:** `3 passed`; `verify_token` é `async`, compara bytes com `hmac.compare_digest`, retorna `None` para token vazio/errado ou servidor sem token e retorna `AccessToken` com `client_id="mcp-agent"` e `scopes=["gm"]` para o token exato.

### S07 — esqueleto: `VttTools.dice_roll`

- **Tipo:** esqueleto
- **Objetivo:** Criar `backend/app/modules/mcp/tools.py` com a classe `VttTools` e a assinatura do método `dice_roll`, ainda sem lógica.
- **Depende de:** S01, S03
- **Arquivos:** `backend/app/modules/mcp/tools.py` (novo)
- **Linhas estimadas:** 24
- **Estado ao final:** módulo importável; `VttTools(dice, initiative)` pode ser instanciado; `await tools.dice_roll("1d6")` levanta `NotImplementedError`; imports de `ToolError`, `DiceError` e `RollEnvelope` já ficam declarados para S09.
- **Pare se:** `backend/app/modules/mcp/tools.py` já existir; não implemente a lógica nem registre tools em `server.py` nesta sessão.
- **Mudança:** arquivo novo `backend/app/modules/mcp/tools.py`:
```python
"""Ferramentas MCP expostas pelo Caverna VTT."""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver.exceptions import ToolError

from app.modules.dice.models import DiceError, RollEnvelope


class VttTools:
    def __init__(self, dice: Any, initiative: Any) -> None:
        self._dice = dice
        self._initiative = initiative

    async def dice_roll(
        self,
        formula: str,
        author: str = "MCP",
        visibility: str = "public",
        seed: str | None = None,
    ) -> RollEnvelope:
        raise NotImplementedError("dice_roll")
```
- **Comando de verificação:** `uv run --directory backend python -c "import asyncio; from app.modules.mcp.tools import VttTools; tools = VttTools(None, None); print(VttTools.__name__); asyncio.run(tools.dice_roll('1d6'))"`
- **Saída esperada:** imprime `VttTools` e depois termina com `NotImplementedError: dice_roll`; exit code diferente de 0.
- **Critério de aceite:** arquivo novo contém exatamente a classe e os imports do bloco; instanciar `VttTools` funciona; chamar `dice_roll` levanta `NotImplementedError`.

### S08 — teste: `dice_roll` (vermelho)

- **Tipo:** teste
- **Objetivo:** Criar os testes de sucesso e de mapeamento de erro do `VttTools.dice_roll`.
- **Depende de:** S07
- **Arquivos:** `backend/tests/test_mcp_tools.py` (novo)
- **Linhas estimadas:** 29
- **Estado ao final:** arquivo de teste criado; os 2 testes falham com `NotImplementedError` do esqueleto.
- **Pare se:** `tests/test_mcp_tools.py` já existir; não altere `tools.py` nesta sessão.
- **Mudança:** arquivo novo `backend/tests/test_mcp_tools.py`:
```python
import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from app.modules.mcp.tools import VttTools


def test_dice_roll_returns_roll_envelope(make_dice_app):
    app = make_dice_app()
    tools = VttTools(app.state.dice, app.state.initiative)

    async def scenario():
        return await tools.dice_roll("2d6+1", author="Agente", visibility="public")

    envelope = asyncio.run(scenario())
    assert envelope.formula == "2d6+1"
    assert envelope.author == "Agente"
    assert envelope.visibility == "public"
    assert envelope.id >= 1


def test_dice_roll_maps_dice_error_to_tool_error(make_dice_app):
    app = make_dice_app()
    tools = VttTools(app.state.dice, app.state.initiative)

    with pytest.raises(ToolError) as excinfo:
        asyncio.run(tools.dice_roll("1d0", author="Agente"))
    assert str(excinfo.value) == "invalid_formula: a die needs at least 1 side, got d0"
```
- **Comando de verificação:** `uv run --directory backend pytest tests/test_mcp_tools.py -q`
- **Saída esperada:** `2 failed`, ambos com `NotImplementedError: dice_roll`; exit code diferente de 0.
- **Critério de aceite:** o arquivo contém os 2 testes acima; ambos falham pelo `NotImplementedError` do esqueleto; nenhum outro arquivo alterado.

### S09 — lógica: `VttTools.dice_roll`

- **Tipo:** logica
- **Objetivo:** Implementar `dice_roll` delegando ao `DiceService` e convertendo `DiceError` em `ToolError`.
- **Depende de:** S08
- **Arquivos:** `backend/app/modules/mcp/tools.py`
- **Linhas estimadas:** 10
- **Estado ao final:** `dice_roll` retorna `RollEnvelope` persistido pelo serviço de dados; erros de domínio viram `ToolError("<code>: <message>")`; os 2 testes de `dice_roll` passam.
- **Pare se:** a linha `raise NotImplementedError("dice_roll")` não ocorrer exatamente uma vez; não altere a assinatura, os imports nem outros métodos.
- **Mudança:** edite `backend/app/modules/mcp/tools.py` (âncora `raise NotImplementedError("dice_roll")`).

Antes:
```python
        raise NotImplementedError("dice_roll")
```

Depois:
```python
        try:
            return await self._dice.roll(
                formula,
                author=author,
                visibility=visibility,
                seed=seed,
            )
        except DiceError as exc:
            raise ToolError(f"{exc.code.value}: {exc.message}") from exc
```

- **Comando de verificação:** `uv run --directory backend pytest tests/test_mcp_tools.py -q`
- **Saída esperada:** `2 passed` e exit code 0.
- **Critério de aceite:** `2 passed`; `dice_roll` delega todos os quatro argumentos posicionais/keyword corretos (`author`, `visibility`, `seed` como keywords) a `self._dice.roll`; `DiceError` vira `ToolError` com `f"{exc.code.value}: {exc.message}"`; somente `tools.py` alterado.

### S10 — esqueleto: `VttTools.initiative_list`

- **Tipo:** esqueleto
- **Objetivo:** Adicionar a assinatura de `VttTools.initiative_list` ao `tools.py`, ainda sem lógica.
- **Depende de:** S09
- **Arquivos:** `backend/app/modules/mcp/tools.py`
- **Linhas estimadas:** 5
- **Estado ao final:** `initiative_list` existe e levanta `NotImplementedError`; os 2 testes de `dice_roll` continuam passando.
- **Pare se:** o trecho do `except DiceError` não ocorrer exatamente uma vez; não altere `dice_roll` nem implemente o método nesta sessão.
- **Mudança:** edite `backend/app/modules/mcp/tools.py` (âncora nas duas últimas linhas de `dice_roll`).

Antes:
```python
        except DiceError as exc:
            raise ToolError(f"{exc.code.value}: {exc.message}") from exc
```

Depois:
```python
        except DiceError as exc:
            raise ToolError(f"{exc.code.value}: {exc.message}") from exc

    async def initiative_list(self) -> dict[str, object]:
        raise NotImplementedError("initiative_list")
```

- **Comando de verificação:** `uv run --directory backend python -c "import asyncio; from app.modules.mcp.tools import VttTools; tools = VttTools(None, None); print(hasattr(tools, 'initiative_list')); asyncio.run(tools.initiative_list())"`
- **Saída esperada:** imprime `True` e depois termina com `NotImplementedError: initiative_list`; exit code diferente de 0.
- **Critério de aceite:** método `async def initiative_list(self) -> dict[str, object]` presente; chamá-lo levanta `NotImplementedError`; `dice_roll` intacto; somente `tools.py` alterado.

### S11 — teste: `initiative_list` (vermelho)

- **Tipo:** teste
- **Objetivo:** Adicionar teste de `VttTools.initiative_list` com ordenação por `value` e turno atual.
- **Depende de:** S10
- **Arquivos:** `backend/tests/test_mcp_tools.py`
- **Linhas estimadas:** 21
- **Estado ao final:** teste novo criado e falhando com `NotImplementedError`; os 2 testes de `dice_roll` continuam passando.
- **Pare se:** as âncoras não ocorrerem exatamente uma vez; não altere `tools.py`.
- **Mudança:** edite `backend/tests/test_mcp_tools.py` em duas âncoras.

1. Âncora do import `from app.modules.mcp.tools import VttTools`:

Antes:
```python
from app.modules.mcp.tools import VttTools
```

Depois:
```python
from app.modules.initiative import EntryCreate
from app.modules.mcp.tools import VttTools
```

2. Âncora na última linha de `test_dice_roll_maps_dice_error_to_tool_error`:

Antes:
```python
    assert str(excinfo.value) == "invalid_formula: a die needs at least 1 side, got d0"
```

Depois:
```python
    assert str(excinfo.value) == "invalid_formula: a die needs at least 1 side, got d0"


def test_initiative_list_returns_sorted_entries(make_dice_app):
    app = make_dice_app()
    state = app.state.initiative
    state.add(EntryCreate(name="Goblin", value=12))
    state.add(EntryCreate(name="Alaric", value=19))
    state.turn = 1
    tools = VttTools(app.state.dice, state)

    result = asyncio.run(tools.initiative_list())
    assert result == {
        "turn": 1,
        "entries": [
            {"id": 2, "name": "Alaric", "value": 19},
            {"id": 1, "name": "Goblin", "value": 12},
        ],
    }
```

- **Comando de verificação:** `uv run --directory backend pytest tests/test_mcp_tools.py -q -k initiative_list`
- **Saída esperada:** `1 failed` com `NotImplementedError: initiative_list`; exit code diferente de 0.
- **Critério de aceite:** o teste novo existe com o nome `test_initiative_list_returns_sorted_entries`; a falha é o `NotImplementedError` do esqueleto; nenhum outro arquivo alterado.

### S12 — lógica: `VttTools.initiative_list`

- **Tipo:** logica
- **Objetivo:** Implementar `initiative_list` retornando turno e entradas serializadas na ordem de `InitiativeState.list()`.
- **Depende de:** S11
- **Arquivos:** `backend/app/modules/mcp/tools.py`
- **Linhas estimadas:** 5
- **Estado ao final:** `initiative_list` retorna um dicionário com `turn` (int) e `entries` (lista de dicionários); o teste de S11 passa.
- **Pare se:** o método esqueleto não ocorrer exatamente uma vez; não altere `initiative_next` (ainda não existe) nem `dice_roll`.
- **Mudança:** edite `backend/app/modules/mcp/tools.py` (âncora no método `initiative_list`).

Antes:
```python
    async def initiative_list(self) -> dict[str, object]:
        raise NotImplementedError("initiative_list")
```

Depois:
```python
    async def initiative_list(self) -> dict[str, object]:
        return {
            "turn": self._initiative.turn,
            "entries": [entry.model_dump() for entry in self._initiative.list()],
        }
```

- **Comando de verificação:** `uv run --directory backend pytest tests/test_mcp_tools.py -q -k initiative_list`
- **Saída esperada:** `1 passed` e exit code 0.
- **Critério de aceite:** `1 passed`; o retorno tem `"turn"` igual a `self._initiative.turn` e `"entries"` com `entry.model_dump()` na ordem de `self._initiative.list()`; somente `tools.py` alterado.

### S13 — esqueleto: `VttTools.initiative_next`

- **Tipo:** esqueleto
- **Objetivo:** Adicionar a assinatura de `VttTools.initiative_next` ao `tools.py`, ainda sem lógica.
- **Depende de:** S12
- **Arquivos:** `backend/app/modules/mcp/tools.py`
- **Linhas estimadas:** 5
- **Estado ao final:** `initiative_next` existe e levanta `NotImplementedError`; testes anteriores de `tools.py` continuam passando.
- **Pare se:** a âncora do fim de `initiative_list` não ocorrer exatamente uma vez; não altere `dice_roll` nem `initiative_list` e não implemente o método nesta sessão.
- **Mudança:** edite `backend/app/modules/mcp/tools.py` (âncora nas duas últimas linhas de `initiative_list`).

Antes:
```python
            "entries": [entry.model_dump() for entry in self._initiative.list()],
        }
```

Depois:
```python
            "entries": [entry.model_dump() for entry in self._initiative.list()],
        }

    async def initiative_next(self) -> dict[str, int | None]:
        raise NotImplementedError("initiative_next")
```

- **Comando de verificação:** `uv run --directory backend python -c "import asyncio; from app.modules.mcp.tools import VttTools; tools = VttTools(None, None); print(hasattr(tools, 'initiative_next')); asyncio.run(tools.initiative_next())"`
- **Saída esperada:** imprime `True` e depois termina com `NotImplementedError: initiative_next`; exit code diferente de 0.
- **Critério de aceite:** método `async def initiative_next(self) -> dict[str, int | None]` presente; chamá-lo levanta `NotImplementedError`; métodos anteriores intactos; somente `tools.py` alterado.

### S14 — teste: `initiative_next` (vermelho)

- **Tipo:** teste
- **Objetivo:** Adicionar testes de avanço/ciclo de turno e de lista vazia para `initiative_next`.
- **Depende de:** S13
- **Arquivos:** `backend/tests/test_mcp_tools.py`
- **Linhas estimadas:** 22
- **Estado ao final:** 2 testes novos criados e falhando com `NotImplementedError`; os 3 testes anteriores continuam passando.
- **Pare se:** a âncora do fim de `test_initiative_list_returns_sorted_entries` não ocorrer exatamente uma vez; não altere `tools.py`.
- **Mudança:** edite `backend/tests/test_mcp_tools.py` (âncora nas três últimas linhas do teste de `initiative_list`).

Antes:
```python
            {"id": 1, "name": "Goblin", "value": 12},
        ],
    }
```

Depois:
```python
            {"id": 1, "name": "Goblin", "value": 12},
        ],
    }


def test_initiative_next_advances_and_cycles(make_dice_app):
    app = make_dice_app()
    state = app.state.initiative
    state.add(EntryCreate(name="Alaric", value=19))
    state.add(EntryCreate(name="Goblin", value=12))
    tools = VttTools(app.state.dice, state)

    assert asyncio.run(tools.initiative_next()) == {"turn": 1}
    assert asyncio.run(tools.initiative_next()) == {"turn": 0}
    assert state.turn == 0


def test_initiative_next_without_entries_returns_none(make_dice_app):
    app = make_dice_app()
    tools = VttTools(app.state.dice, app.state.initiative)

    assert asyncio.run(tools.initiative_next()) == {"turn": None}
```

- **Comando de verificação:** `uv run --directory backend pytest tests/test_mcp_tools.py -q -k initiative_next`
- **Saída esperada:** `2 failed`, ambos com `NotImplementedError: initiative_next`; exit code diferente de 0.
- **Critério de aceite:** os 2 testes novos existem com os nomes do bloco; falham pelo `NotImplementedError` do esqueleto; nenhum outro arquivo alterado.

### S15 — lógica: `VttTools.initiative_next`

- **Tipo:** logica
- **Objetivo:** Implementar `initiative_next` delegando a `InitiativeState.next_turn()`.
- **Depende de:** S14
- **Arquivos:** `backend/app/modules/mcp/tools.py`
- **Linhas estimadas:** 1
- **Estado ao final:** `initiative_next` retorna `{"turn": <int | None>}`; todos os 5 testes de `test_mcp_tools.py` passam.
- **Pare se:** a linha do stub não ocorrer exatamente uma vez; não altere os outros métodos.
- **Mudança:** edite `backend/app/modules/mcp/tools.py` (âncora `raise NotImplementedError("initiative_next")`).

Antes:
```python
        raise NotImplementedError("initiative_next")
```

Depois:
```python
        return {"turn": self._initiative.next_turn()}
```

- **Comando de verificação:** `uv run --directory backend pytest tests/test_mcp_tools.py -q`
- **Saída esperada:** `5 passed` e exit code 0.
- **Critério de aceite:** `5 passed`; `initiative_next` retorna `{"turn": self._initiative.next_turn()}`; somente `tools.py` alterado.

### S16 — wiring: fábrica `build_server`

- **Tipo:** wiring
- **Objetivo:** Criar `server.py` com `build_server(token, tools)` montando o `MCPServer` com autenticação Bearer e as três tools registradas.
- **Depende de:** S06, S15
- **Arquivos:** `backend/app/modules/mcp/server.py` (novo)
- **Linhas estimadas:** 44
- **Estado ao final:** módulo importável; `build_server("x", VttTools(None, None))` retorna um `MCPServer` com `token_verifier` e `AuthSettings` e três tools registradas; ainda sem rota HTTP (S17).
- **Pare se:** `from mcp.server import MCPServer` ou `AuthSettings` falhar (confira S01); não chame `streamable_http_app()` aqui e não registre rotas nesta sessão.
- **Mudança:** arquivo novo `backend/app/modules/mcp/server.py`:
```python
"""Fábrica do servidor MCP do Caverna VTT."""

from __future__ import annotations

from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from pydantic import AnyHttpUrl

from .auth import StaticTokenVerifier
from .tools import VttTools


def build_server(token: str, tools: VttTools) -> MCPServer:
    server = MCPServer(
        name="caverna-vtt",
        instructions=(
            "Servidor MCP do Caverna VTT. Use dice_roll para rolar dados, "
            "initiative_list para consultar a iniciativa e initiative_next "
            "para avançar o turno."
        ),
        token_verifier=StaticTokenVerifier(token),
        auth=AuthSettings(
            issuer_url=AnyHttpUrl("http://localhost:8000"),
            resource_server_url=AnyHttpUrl("http://localhost:8000/mcp/"),
            required_scopes=["gm"],
            validate_token_resource=False,
        ),
    )
    server.add_tool(
        tools.dice_roll,
        name="dice_roll",
        description="Rola uma fórmula de dados e devolve o resultado persistido.",
    )
    server.add_tool(
        tools.initiative_list,
        name="initiative_list",
        description="Lista as entradas da iniciativa e o turno atual.",
    )
    server.add_tool(
        tools.initiative_next,
        name="initiative_next",
        description="Avança o turno da iniciativa e devolve o novo turno.",
    )
    return server
```
- **Comando de verificação:** `uv run --directory backend python -c "from app.modules.mcp.server import build_server; from app.modules.mcp.tools import VttTools; server = build_server('x', VttTools(None, None)); print(type(server).__name__)"`
- **Saída esperada:** `MCPServer` e exit code 0.
- **Critério de aceite:** o arquivo contém exatamente o bloco; `build_server` cria `MCPServer` com `name="caverna-vtt"`, `StaticTokenVerifier(token)`, `AuthSettings` com `required_scopes=["gm"]` e `validate_token_resource=False`, e registra `dice_roll`, `initiative_list` e `initiative_next` via `add_tool`; comando imprime `MCPServer`.

### S17 — wiring: `register(app)` monta o endpoint `/mcp/`

- **Tipo:** wiring
- **Objetivo:** Substituir o `register` vazio pela montagem do app Streamable HTTP em `/mcp`, criando `VttTools` e servidor com o token da configuração.
- **Depende de:** S03, S04, S16
- **Arquivos:** `backend/app/modules/mcp/__init__.py`
- **Linhas estimadas:** 14
- **Estado ao final:** `create_app` registra `mcp` depois de `dice` e `initiative`; o mount `/mcp` acontece antes de `mount_frontend`; `app.state.mcp` e `app.state.mcp_session_manager` preenchidos; `/api/health` mostra módulos `["initiative", "dice", "mcp"]`.
- **Pare se:** as duas âncoras não ocorrerem exatamente uma vez; não edite `main.py`, não altere o `Module` declarado no arquivo e não mova o mount para depois de `mount_frontend`.
- **Mudança:** edite `backend/app/modules/mcp/__init__.py` em duas âncoras.

1. Âncora do import `from app.core.registry import Module`:

Antes:
```python
from app.core.registry import Module
```

Depois:
```python
from app.core.registry import Module

from .server import build_server
from .tools import VttTools
```

2. Âncora da função `register`:

Antes:
```python
def register(app: FastAPI) -> None:
    return None
```

Depois:
```python
def register(app: FastAPI) -> None:
    settings = app.state.settings
    tools = VttTools(app.state.dice, app.state.initiative)
    server = build_server(settings.mcp_token, tools)
    app.mount(
        "/mcp",
        server.streamable_http_app(streamable_http_path="/", json_response=True),
    )
    app.state.mcp = server
    app.state.mcp_session_manager = server.session_manager
```

- **Comando de verificação:** `uv run --directory backend python -c "from pathlib import Path; from app.config import Settings; from app.main import create_app; app = create_app(Settings(mcp_token='t', frontend_dist=Path('__missing_dist__'), database_url='memory://')); print(app.state.mounted_modules, app.state.mcp is not None, app.state.mcp_session_manager is not None)"`
- **Saída esperada:** a última linha contém `['initiative', 'dice', 'mcp'] True True` e exit code 0 (um aviso de `database_url` não-SQLite em stderr é esperado).
- **Critério de aceite:** comando imprime a lista e dois `True`; `register` lê `app.state.settings.mcp_token`, monta `/mcp` com `streamable_http_path="/"` e `json_response=True`, guarda servidor e session manager em `app.state`; `test_app.py` continua com `6 passed`.

### S18 — teste: endpoint `/mcp/` e tools em memória

- **Tipo:** teste
- **Objetivo:** Provar a barreira Bearer no HTTP real do app e listar/chamar as três tools pelo cliente em memória do SDK.
- **Depende de:** S17
- **Arquivos:** `backend/tests/test_mcp_app.py` (novo)
- **Linhas estimadas:** 53
- **Estado ao final:** 2 testes novos passando contra o app completo (HTTP com lifespan) e contra `build_server` em memória; suíte `test_mcp_app.py` verde.
- **Pare se:** o endpoint `/mcp/` responder 404/405, ou o `TestClient` não usar `base_url="http://localhost:8000"` (Host `testserver` gera 421 depois da auth), ou `Client` em memória exigir token; não altere código de produção nesta sessão.
- **Mudança:** arquivo novo `backend/tests/test_mcp_app.py`:
```python
import asyncio

from fastapi.testclient import TestClient
from mcp import Client

from app.modules.mcp.server import build_server
from app.modules.mcp.tools import VttTools

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0.1"},
    },
}
HEADERS = {"Accept": "application/json, text/event-stream"}


def test_mcp_endpoint_requires_bearer_token(make_dice_app):
    app = make_dice_app(mcp_token="test-token")
    with TestClient(app, base_url="http://localhost:8000") as client:
        assert client.post("/mcp/", json=INITIALIZE, headers=HEADERS).status_code == 401
        wrong = {"Authorization": "Bearer errado", **HEADERS}
        assert client.post("/mcp/", json=INITIALIZE, headers=wrong).status_code == 401
        ok = {"Authorization": "Bearer test-token", **HEADERS}
        response = client.post("/mcp/", json=INITIALIZE, headers=ok)
        assert response.status_code == 200
        assert response.json()["result"]["serverInfo"]["name"] == "caverna-vtt"


def test_mcp_server_lists_and_calls_tools(make_dice_app):
    app = make_dice_app(mcp_token="test-token")
    server = build_server("test-token", VttTools(app.state.dice, app.state.initiative))

    async def scenario():
        async with Client(server, raise_exceptions=False) as client:
            listed = await client.list_tools()
            assert sorted(tool.name for tool in listed.tools) == ["dice_roll", "initiative_list", "initiative_next"]
            roll = await client.call_tool("dice_roll", {"formula": "2d6+1", "author": "Agente"})
            assert roll.is_error is False
            assert roll.structured_content["formula"] == "2d6+1"
            assert roll.structured_content["author"] == "Agente"
            bad = await client.call_tool("dice_roll", {"formula": "1d0"})
            assert bad.is_error is True and "invalid_formula:" in bad.content[0].text
            listed_init = await client.call_tool("initiative_list", {})
            assert listed_init.structured_content == {"turn": 0, "entries": []}
            nxt = await client.call_tool("initiative_next", {})
            assert nxt.structured_content == {"turn": None}

    asyncio.run(scenario())
```
- **Comando de verificação:** `uv run --directory backend pytest tests/test_mcp_app.py -q`
- **Saída esperada:** `2 passed` e exit code 0.
- **Critério de aceite:** `2 passed`; HTTP sem token e com token errado retorna 401; token correto inicializa e devolve `serverInfo.name == "caverna-vtt"`; cliente em memória lista as 3 tools, chama `dice_roll` com sucesso e com erro `isError`/`invalid_formula`, e chama `initiative_list`/`initiative_next`; somente o arquivo novo de teste foi criado.

### S19 — docs: `README.md` com configuração e uso do MCP

- **Tipo:** docs
- **Objetivo:** Documentar `VTT_MCP_TOKEN`, o endpoint `/mcp/` e as três tools no README, corrigindo o padrão de `VTT_ENABLED_MODULES`.
- **Depende de:** S17
- **Arquivos:** `README.md`
- **Linhas estimadas:** 19
- **Estado ao final:** tabela de configuração lista `VTT_ENABLED_MODULES` com padrão `initiative,dice,mcp` e `VTT_MCP_TOKEN`; seção `Servidor MCP (agentes)` antes de `## Decisões` com endpoint, token e tools.
- **Pare se:** qualquer âncora não ocorrer exatamente uma vez; não edite `ARCHITECTURE.md`, ADRs nem specs.
- **Mudança:** edite `README.md` em duas âncoras.

1. Âncora da linha de `VTT_ENABLED_MODULES` na tabela de configuração:

Antes:
```markdown
| `VTT_ENABLED_MODULES` | `initiative` | módulos internos ativos (lista ou `a,b`) |
```

Depois:
```markdown
| `VTT_ENABLED_MODULES` | `initiative,dice,mcp` | módulos internos ativos (lista ou `a,b`) |
| `VTT_MCP_TOKEN` | vazio | token Bearer do servidor MCP; vazio rejeita todas as requisições |
```

2. Âncora do início de `## Decisões`:

Antes:
```markdown
## Decisões

- [ADR 0001](docs/adr/0001-arquitetura-modular.md) — monólito modular com registry
```

Depois:
````markdown
## Servidor MCP (agentes)

O backend expõe um servidor MCP (Streamable HTTP) em `http://127.0.0.1:8000/mcp/`
(barra final obrigatória). Configure um token secreto e suba o servidor:

```bash
export VTT_MCP_TOKEN="troque-este-token"
uv run --directory backend uvicorn app.main:app --reload
```

O cliente MCP envia `Authorization: Bearer $VTT_MCP_TOKEN`. Tools disponíveis:
`dice_roll`, `initiative_list` e `initiative_next`. Sem `VTT_MCP_TOKEN` ou com token
errado o endpoint responde 401; somente Host localhost é aceito na fase 1.

## Decisões

- [ADR 0001](docs/adr/0001-arquitetura-modular.md) — monólito modular com registry
````

- **Comando de verificação:** `uv run --directory backend python -c "from pathlib import Path; text = Path('../README.md').read_text(encoding='utf-8'); assert 'VTT_MCP_TOKEN' in text and 'http://127.0.0.1:8000/mcp/' in text and 'dice_roll' in text and 'initiative,dice,mcp' in text; print('README ok')"`
- **Saída esperada:** `README ok` e exit code 0.
- **Critério de aceite:** o comando imprime `README ok`; a tabela tem as duas linhas conforme o bloco; a seção MCP aparece antes de `## Decisões`; somente `README.md` alterado.

### S20 — verificação: suíte completa

- **Tipo:** verificacao
- **Objetivo:** Confirmar a integração final executando a suíte do repo sem adicionar código.
- **Depende de:** S18, S19
- **Arquivos:** nenhum
- **Linhas estimadas:** 0
- **Estado ao final:** suíte backend completa com 67 testes passando e frontend com 24 testes passando; nenhum arquivo novo ou modificado nesta sessão.
- **Pare se:** qualquer teste falhar, a contagem divergir de 67 no backend ou de 24 no frontend, ou for necessário editar código; pare e reporte a sessão culpada em vez de corrigir aqui.
- **Mudança:** nenhuma alteração de arquivos; execute apenas o comando de verificação.
- **Comando de verificação:** `make test`
- **Saída esperada:** backend termina com `67 passed` e frontend termina com `24 passed`; exit code 0 (o aviso de depreciação do `TestClient` é permitido).
- **Critério de aceite:** `make test` retorna exit code 0; backend com `67 passed` e frontend com `24 passed`; `git status --short` não mostra arquivo criado ou alterado por esta sessão.

## Riscos

| Risco | Mitigação fechada |
| --- | --- |
| Token estático vazado em `.env`, histórico do shell ou log de processo | Fase 1 local-first; `mcp_token` não aparece em `/api/config`, não é logado e não é gravado no banco; rotação = trocar `VTT_MCP_TOKEN` e reiniciar o backend. OAuth/UI ficam para fase 2. |
| Cliente usa `/mcp` sem barra final ou Host fora de localhost | Contrato e README fixam `http://127.0.0.1:8000/mcp/` com barra final; `/mcp` responde 405 e Host remoto responde 421 pela allowlist padrão do SDK; S18 testa com `base_url="http://localhost:8000"`; não usar o parâmetro `host=` para desligar a proteção. |
| Cliente tenta descoberta OAuth a partir do `WWW-Authenticate` do 401 | Fase 1 aceita somente Bearer estático configurado manualmente; o fluxo OAuth/metadata não faz parte do contrato e fica para a fase 2. |
| Reutilizar o mesmo app/gerenciador em dois blocos `with TestClient(app)` | `session_manager.run()` só pode ser entrado uma vez por instância; cada teste cria app novo via `make_dice_app`; o uvicorn real entra uma vez no lifespan. |
| Dependência transitiva grande de `mcp` (inclui `httpx2`, `pyjwt`, `cryptography`, entre outras) | Versão fixada em `mcp==2.4.1` e registrada em `backend/uv.lock` por `uv add` verificado; dev continua com `httpx>=0.29.0` para o `TestClient`. |
| Mount `/mcp` disputar com a SPA ou rotas `/api` | `register` do módulo roda dentro de `registry.mount`, antes de `mount_frontend`; `test_app.py` inteiro (6 testes) e o fallback SPA são verificados em S04/S17/S20. |
| Operador esquece de definir `VTT_MCP_TOKEN` | Fail-closed: sem token configurado toda requisição a `/mcp/` recebe 401, mas o VTT continua subindo; README documenta a variável e S06 cobre token vazio. |
| Exceção inesperada em uma tool virar crash sanitizado pouco útil | Apenas `DiceError` é convertida em `ToolError` legível; os testes de S08/S18 cobrem o caminho de erro esperado; erros internos continuam sendo bugs a corrigir, não contrato. |

## Incertezas, stubs e decisões assumidas

**Incertezas abertas:** nenhuma. As APIs externas foram conferidas na tag `v2.4.1` e executadas localmente nas versões pinadas em 2026-12-22; os comportamentos de transporte, auth, lifespan, schemas e erros estão registrados na Base verificada no repo.

**Stubs temporários (todos fechados antes de S20):**

| Stub | Sessão que cria | Sessão que fecha |
| --- | --- | --- |
| `register(app)` sem efeito no pacote `mcp` | S03 | S17 |
| `VttTools.dice_roll` com `NotImplementedError` | S07 | S09 |
| `VttTools.initiative_list` com `NotImplementedError` | S10 | S12 |
| `VttTools.initiative_next` com `NotImplementedError` | S13 | S15 |
| Testes vermelhos de S02, S05, S08, S11 e S14 | S02, S05, S08, S11, S14 | S04, S06, S09, S12, S15 |

**Decisões assumidas fechadas:**

- `VTT_MCP_TOKEN` vazio mantém o servidor no ar e rejeita todo Bearer com 401, em vez de abortar o boot; o app local não fica indisponível por falta de configuração de MCP.
- `Settings.enabled_modules` padrão passa a `("initiative", "dice", "mcp")` e o README é corrigido de `initiative` para `initiative,dice,mcp`; desligar MCP é remover `mcp` da variável de ambiente.
- `AuthSettings` usa URLs fixas `http://localhost:8000` e `http://localhost:8000/mcp/`, `required_scopes=["gm"]` e `validate_token_resource=False`; não há OAuth, emissor externo nem validação de `resource` na fase 1.
- A comparação do token usa `hmac.compare_digest` sobre bytes UTF-8, evitando exceção de tipo com header não-ASCII e cobrindo o caso com `verify_token("sénha")`.
- O Bearer MCP é independente do cookie de GM do frontend; qualquer token válido tem papel GM e pode usar `visibility="gm_only"` em `dice_roll`.
- `dice_roll` usa `author="MCP"` como padrão do método; string vazia ou só espaços continua virando `"Jogador"` pela regra existente de `sanitize_author`; `visibility` e `seed` são repassados ao `DiceService` sem validação duplicada na tool.
- `initiative_list` serializa `Entry` com `entry.model_dump()` e preserva a ordem de `InitiativeState.list()`; `initiative_next` devolve `{"turn": None}` quando a lista está vazia.
- O teste HTTP usa `base_url="http://localhost:8000"` e o teste funcional usa `Client(server)` em memória; o cliente em memória ignora a camada HTTP/Bearer por desenho do SDK.
- Nenhum ADR ou `ARCHITECTURE.md` é criado ou editado: a feature segue o ADR 0001, é reversível por `VTT_ENABLED_MODULES` e a documentação fica concentrada no `README.md`.

## Checklist final

- [x] Os 13 headings obrigatórios existem na ordem exigida, sem numeração nem extras: Objetivo, Como usar esta spec, Escopo, Aplicabilidade, Base verificada no repo, Decisões fechadas, Contrato, Inventário de unidades, Sessões, Sessões detalhadas, Riscos, Incertezas, stubs e decisões assumidas, Checklist final.
- [x] Inventário com 20 linhas = 20 sessões na tabela de Sessões = 20 seções detalhadas S01–S20; 0 sessões opcionais e nenhum ID fora da sequência.
- [x] Cada sessão tem exatamente um tipo permitido e uma unidade; todas as sessões citam no máximo 2 arquivos e somam no máximo 53 linhas estimadas (teto 60 por sessão).
- [x] S01–S19 (todas as sessões core exceto a verificação S20) têm bloco cercado; S20 não adiciona código nem bloco de mudança.
- [x] Arquivos novos aparecem inteiros no bloco; edições usam âncora textual única com Antes/Depois; não há marcador pendente, placeholder, reticência nem instrução vaga.
- [x] Ordem respeita dependência antes do import, config antes do uso, auth antes do uso, esqueleto antes da lógica, teste vermelho antes da lógica, wiring depois da unidade e verificação integrada por última; nenhuma sessão usa símbolo, auth ou arquivo de sessão posterior; nenhum arquivo novo fica órfão.
- [x] Aplicabilidade cobre dependência, migração/dados, auth/permissão, validação de entrada, interface pública, config/ambiente e documentação, citando apenas sessões existentes.
- [x] Evidência externa registra biblioteca, versão `2.4.1`, URLs oficiais, data 2026-12-22, imports, assinaturas, exemplos oficiais e verificações locais de HTTP/auth/lifespan/schemas/erros/`uv add`.
- [x] Totais de linhas: 1+1+40+7+23+20+24+29+10+5+21+5+5+22+1+44+14+53+19+0 = 344, igual ao total declarado em Como usar esta spec.
- [x] Testes vermelhos de S02, S05, S08, S11 e S14 têm falha esperada declarada e são fechados em S04, S06, S09, S12 e S15; S20 espera 67 testes no backend e 24 no frontend.
- [x] Nenhuma das expressões vagas proibidas pela regra de incerteza aparece em Contrato, Sessões detalhadas ou Incertezas, stubs e decisões assumidas.
- [x] O único arquivo criado ou editado por esta atividade de planejamento é `docs/specs/0002-servidor-mcp.md`; `docs/specs/0001-modulo-dice.md` permanece intacta.

