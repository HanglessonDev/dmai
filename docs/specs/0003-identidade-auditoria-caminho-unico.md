# Spec 0003: Identidade, auditoria e caminho único dos agentes

**Status:** Implementada

**Autor:** sessão de planejamento

**Data:** 2026-12-23

**Substitui:** nada; estende a Spec 0002

**Relacionado:** Spec 0001, Spec 0002, ADR 0001, ADR 0002, `docs/ROADMAP-AGENTES.md` F1

## Objetivo

Agentes MCP passam a ter identidade própria por token, com papel e assento; `author` deixa de ser argumento livre; rolagem e avanço de iniciativa executam pelo mesmo caminho de autorização, rate limit, idempotência, auditoria e broadcast usado por REST e WebSocket.

## Como usar esta spec

Executor alvo: modelo fraco. Princípio: 1 sessão = 1 tipo + 1 unidade, no máximo 2 arquivos e cerca de 50 linhas, salvo sessão marcada como integração.

Entregue ao executor este cabeçalho, o contrato e uma sessão por vez. Ele executa só a sessão pedida, não antecipa a próxima e não refatora fora do escopo. Se o código divergir do bloco Antes, ele para e reporta em vez de adaptar por conta própria.

Baseline obrigatória antes da S01: correções pós-Spec 0002 commitadas, incluindo `backend/tests/test_initiative.py` e `backend/tests/test_ws_hub.py`; `uv run --directory backend pytest` com 99 passed em 2026-12-23.

Totais: 18 sessões core, 0 opcionais.

## Escopo

Entra: registro de clientes MCP por configuração com hash de token; identidade `client_id` + `seat_id` + papel `gm|player`; remoção de `author` e `seed` da tool `dice_roll`; autorização `gm_only` e `initiative_next` por papel; gateways de ação para dice e initiative; rate limit compartilhado; broadcast WS de `dice.result` e `initiative.updated`; auditoria persistente sem token; idempotência opcional nas tools mutáveis; rotação e revogação por configuração; testes e documentação.

Não entra: OAuth, UI de tokens, emissão de token por endpoint, novas tools, chat, resources, prompts, quotas por custo, deploy remoto, TLS, allowed hosts, persistência da iniciativa, mudança visual no frontend.

## Aplicabilidade

| Item | Aplica? | Sessão ou motivo |
| --- | --- | --- |
| Dependência nova | não | usa FastAPI, pydantic-settings, SQLite e SDK MCP já instalados |
| Migração ou dados | sim | S05 e S06 criam tabelas `core_audit_log` e `core_idempotency` com `CREATE TABLE IF NOT EXISTS` |
| Auth ou permissão | sim | S01 a S04, S08, S11, S13 a S15 |
| Validação de entrada | sim | S02 valida registro de clientes; S13 valida chave de idempotência |
| Interface pública | sim | schema MCP muda: sai `author`, entra `idempotency_key` opcional |
| Config ou ambiente | sim | S02 adiciona `VTT_MCP_TOKENS`; `VTT_MCP_TOKEN` vira legado |
| Documentação | sim | S17 |

## Base verificada no repo

| Fato usado nesta spec | Evidência |
| --- | --- |
| Roadmap F1 pede tokens por agente, papel e assento, `author` derivado, `gm_only`, rate limit, broadcast, auditoria e rotação ou revogação | `docs/ROADMAP-AGENTES.md`, seção F1 |
| Critério F1 exige player barrado em `gm_only`, broadcast `dice.result`, rate limit MCP, `author` igual ao `client_id` e auditoria com `client_id`, nunca token | `docs/ROADMAP-AGENTES.md`, critérios F1, já corrigido localmente |
| REST de rolagem valida `gm_only`, mas chama `DiceService.roll` direto, sem rate limit e sem broadcast | `backend/app/modules/dice/__init__.py`, rota `POST /api/modules/dice/roll` |
| WS de rolagem tem rate limit por conexão, valida `gm_only`, chama `DiceService.roll` e faz broadcast `dice.result` só para GM quando privado | `backend/app/modules/dice/__init__.py`, handler `on_dice_roll` |
| Rate limiter atual é token bucket em memória com chave `int` | `backend/app/modules/dice/limits.py`, classe `RateLimiter` |
| Verificador MCP atual aceita um token estático e devolve `client_id="mcp-agent"`, `scopes=["gm"]` | `backend/app/modules/mcp/auth.py` |
| Servidor MCP atual exige scope `gm` em toda requisição | `backend/app/modules/mcp/server.py`, `AuthSettings(required_scopes=["gm"])` |
| Módulo MCP recebe `app.state.dice` e `app.state.initiative` e monta `/mcp` | `backend/app/modules/mcp/__init__.py` |
| Iniciativa REST já é leitura pública e mutação GM-only após as correções | `backend/app/modules/initiative/__init__.py`, função `require_gm` |
| `Settings` usa prefixo `VTT_`, `.env` e validadores pydantic | `backend/app/config.py` |
| SQLite local é o banco padrão; URL não SQLite usa fallback em memória nos stores existentes | `backend/app/config.py`, `backend/app/modules/dice/store.py`, `backend/app/core/auth.py` |

Evidência externa do SDK MCP:

- A documentação oficial do SDK Python mostra `get_access_token()` dentro de handlers, retornando o `AccessToken` produzido pelo `TokenVerifier`, com `client_id` e `scopes`; fora de requisição HTTP autenticada retorna `None`, inclusive no `Client` em memória. Fonte: `https://py.sdk.modelcontextprotocol.io/run/authorization/`.
- A mesma documentação define `required_scopes` como scopes que todo token precisa carregar. Portanto `required_scopes=["gm"]` impediria token `player`; esta spec troca o scope obrigatório para `vtt:access` e trata papel como scope separado lido dentro da tool.
- Não usar `claims` nem `subject` nesta fase. Papel e assento vão em scopes (`role:gm`, `role:player`, `seat:<seat_id>`) para não depender de campos além de `client_id` e `scopes`, já usados na Spec 0002.

## Decisões fechadas

O executor não reabre estas decisões.

| Decisão | Escolha | Motivo |
| --- | --- | --- |
| Fonte de identidade MCP | `VTT_MCP_TOKENS` em JSON com hash SHA-256 do token | sem UI e sem endpoint de emissão nesta fase; token puro não fica no servidor |
| Legado | `VTT_MCP_TOKEN` continua aceito só quando `VTT_MCP_TOKENS` está vazio, como `client_id="mcp-agent"`, `seat_id="gm"`, papel `gm` | não quebra o cliente OpenCode atual |
| Conflito de config | `VTT_MCP_TOKEN` e `VTT_MCP_TOKENS` preenchidos ao mesmo tempo é erro de startup | evita identidade ambígua e token esquecido valendo |
| Rotação | duas entradas com mesmo `client_id`, `seat_id` e papel, hashes diferentes, podem coexistir; revogar é remover a entrada e reiniciar | rotação sem downtime de identidade, revogação explícita |
| Assento | `seat_id` é obrigatório e estável; dois `client_id` diferentes não ocupam o mesmo `seat_id` | assento representa o lugar na mesa, não a credencial |
| Author MCP | `author` do envelope é exatamente o `client_id` | critério verificável do roadmap; nome livre continua só para humano web e WS |
| Schema MCP | `dice_roll(formula, visibility="public", idempotency_key=None)`; sem `author`, sem `seed` | cliente não escolhe identidade nem pré-computa rolagem |
| Papel em scope | scopes são `vtt:access`, `role:gm` ou `role:player`, `seat:<seat_id>` | SDK exige scope comum e a tool lê papel e assento |
| Falha fechada | tool mutável sem identidade HTTP válida retorna `ToolError("forbidden: identidade MCP ausente")` | `Client` em memória não vira bypass de autorização |
| Caminho único | gateways de módulo executam autorização, idempotência, rate limit, domínio, auditoria e broadcast | REST, WS e MCP param de duplicar regra |
| Rate limit | mesmo limiter do dice, chave textual namespaced por transporte e identidade | MCP não ganha bucket infinito nem consome o bucket de outro agente |
| Broadcast privado | `dice.result` com `visibility="gm_only"` vai só para conexões WS com papel `gm` | mantém a regra atual do WS |
| Iniciativa | `initiative_next` é GM-only em REST e MCP; broadcast `initiative.updated` para todos | mutar combate já é GM-only após as correções |
| Auditoria | grava `client_id`, `seat_id`, papel, transporte, ação, args saneados, resultado e erro; nunca token, hash, cookie ou senha | auditoria útil sem virar vazamento de credencial |
| Idempotência | chave opcional por `client_id` + tool + chave; mesma chave e mesmos args devolve a resposta gravada; mesma chave e args diferentes é conflito | retry de agente não duplica rolagem nem turno |
| Persistência nova | SQLite quando `database_url` é SQLite; memória quando não é | segue o padrão local-first existente |
| Frontend | nenhuma mudança visual; só passa a receber broadcasts que já sabe exibir ou pode ignorar `initiative.updated` até a F2 | F1 é backend e contrato |

## Contrato

### Configuração de clientes MCP

`VTT_MCP_TOKENS` é uma lista JSON. Exemplo:

```json
[
  {
    "client_id": "gm-agent",
    "seat_id": "gm",
    "role": "gm",
    "token_sha256": "<64 hex minusculos>"
  },
  {
    "client_id": "alaric-agent",
    "seat_id": "alaric",
    "role": "player",
    "token_sha256": "<64 hex minusculos>"
  }
]
```

Regras de validação:

- `client_id` e `seat_id`: regex `^[a-z0-9][a-z0-9_-]{0,63}$`.
- `role`: somente `gm` ou `player`.
- `token_sha256`: exatamente 64 caracteres hexadecimais minúsculos.
- Hash repetido é erro.
- Mesmo `client_id` com papel ou assento diferente é erro.
- Mesmo `seat_id` com `client_id` diferente é erro.
- Token apresentado com menos de 32 caracteres não casa com registro novo; o legado `VTT_MCP_TOKEN` mantém o comportamento atual para não quebrar setup existente.
- Comparação é por digest SHA-256 do token apresentado contra todos os hashes registrados, com `hmac.compare_digest`, sem retorno antecipado no primeiro match.

Geração de token e hash para documentação:

```powershell
python -c "import hashlib,secrets; t=secrets.token_urlsafe(32); print(t); print(hashlib.sha256(t.encode()).hexdigest())"
```

O token puro vai no cliente MCP. Só o hash vai no `.env` do servidor.

### Identidade interna

Criar `backend/app/core/actors.py`:

```python
@dataclass(frozen=True)
class Actor:
    client_id: str
    seat_id: str
    role: Literal["gm", "player"]
    transport: Literal["mcp", "rest", "ws"]
    author: str
    rate_key: str
```

Regras:

- MCP: `author == client_id`; `rate_key == f"mcp:{client_id}"`.
- REST: `client_id` é `web-gm` ou `web-player`; `seat_id` igual ao `client_id`; `author` é o autor humano saneado pelo dice; `rate_key` inclui papel e host do cliente.
- WS: `client_id` é `ws-gm` ou `ws-player`; `seat_id` igual ao `client_id`; `author` é o autor humano saneado pelo dice; `rate_key` inclui `id(websocket)` para preservar o limite por conexão.
- Erro de ação compartilhado: `ActionError(code, message, status_code=400)` em `backend/app/core/actors.py`, com `to_payload()` no formato `{"code": ..., "message": ..., "position": None}` quando usado pelo dice.

### Auditoria

Criar `backend/app/core/audit.py` com store SQLite e memória.

Tabela:

```sql
CREATE TABLE IF NOT EXISTS core_audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  client_id TEXT NOT NULL,
  seat_id TEXT NOT NULL,
  role TEXT NOT NULL,
  transport TEXT NOT NULL,
  action TEXT NOT NULL,
  args_json TEXT NOT NULL,
  status TEXT NOT NULL,
  result_ref TEXT,
  error_code TEXT,
  idempotency_key_hash TEXT
);
CREATE INDEX IF NOT EXISTS core_audit_log_created_at ON core_audit_log(created_at DESC);
CREATE INDEX IF NOT EXISTS core_audit_log_client_id ON core_audit_log(client_id, created_at DESC);
```

Contrato:

- `status` é `started`, `ok`, `error` ou `replayed`.
- Antes de executar ação mutável, grava `started`. Se essa gravação falhar, a ação não executa.
- Depois, atualiza para `ok`, `error` ou `replayed`, com `result_ref` como `roll:<id>` ou `turn:<n>`.
- `args_json` contém só args de domínio saneados. Para `dice_roll`: `formula` truncada em 200 caracteres e `visibility`. Para `initiative_next`: `{}`. Para `initiative_list`: não audita leitura nesta fase.
- `idempotency_key_hash` é SHA-256 da chave quando houver; a chave pura não é gravada.
- Nenhum campo pode conter token, hash de token, cookie, senha ou header `Authorization`. Teste deve procurar o token usado no fluxo dentro de todas as linhas gravadas e falhar se encontrar.

### Idempotência

Criar `backend/app/core/idempotency.py` com store SQLite e memória.

Tabela:

```sql
CREATE TABLE IF NOT EXISTS core_idempotency (
  client_id TEXT NOT NULL,
  action TEXT NOT NULL,
  key_hash TEXT NOT NULL,
  request_hash TEXT NOT NULL,
  response_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  PRIMARY KEY (client_id, action, key_hash)
);
```

Contrato:

- Chave pública opcional: string de 1 a 128 caracteres, sem espaços nas pontas depois do trim; vazia vira `None`.
- `key_hash` é SHA-256 da chave. `request_hash` é SHA-256 do JSON canônico dos args de domínio, com chaves ordenadas.
- Mesma chave e mesmo `request_hash`: devolve `response_json` desserializado, sem executar domínio, sem consumir rate limit e sem novo broadcast.
- Mesma chave e `request_hash` diferente: `ActionError("idempotency_conflict", "chave de idempotência reutilizada com argumentos diferentes", status_code=409)`.
- Expiração: 24 horas. Linha expirada é apagada na leitura e a ação pode executar de novo.
- Concorrência: um `asyncio.Lock` por processo serializa ações com chave enquanto verifica, executa e grava. O projeto assume um worker por container; escala horizontal fica fora desta spec.
- Limite conhecido: crash depois de persistir a rolagem e antes de gravar idempotência ainda pode duplicar no retry. Registrar isso na documentação da F1; não inventar transação distribuída nesta fase.

### Gateway de dice

Criar `backend/app/modules/dice/gateway.py` com `DiceGateway`.

Interface pública do módulo dice passa a expor `DiceGateway` em `backend/app/modules/dice/__init__.py`, junto de `DiceError`, `DiceService` e `RollEnvelope`. Outros módulos importam do pacote, nunca de submódulos internos.

Método:

```python
async def roll(
    self,
    actor: Actor,
    *,
    formula: str,
    visibility: Literal["public", "gm_only"] = "public",
    idempotency_key: str | None = None,
    request_id: object = None,
) -> RollEnvelope:
    ...
```

Ordem obrigatória:

1. Se `visibility == "gm_only"` e `actor.role != "gm"`, erro `forbidden` com status 403. Não consome rate limit, não grava rolagem, audita `error`.
2. Se houver chave de idempotência e já existir resposta igual, audita `replayed` e devolve o envelope gravado.
3. Rate limit por `actor.rate_key`. Estouro vira `DiceError` ou `ActionError` com código `rate_limited`, preservando a mensagem atual com capacidade e janela.
4. Chama `DiceService.roll(formula, author=actor.author, visibility=visibility)`. Nunca passa `seed` vindo de cliente.
5. Grava idempotência quando houver chave.
6. Broadcast `dice.result` no formato atual do WS: `type`, `request_id`, `author`, `visibility`, `roll`. Se `gm_only`, só papel `gm`.
7. Audita `ok` com `result_ref=f"roll:{envelope.id}"`.

REST `POST /api/modules/dice/roll` e WS `dice.roll` passam a chamar o gateway. O WS continua respondendo `dice.error` para o socket que chamou quando o gateway levanta erro. REST continua devolvendo o envelope e erro HTTP com payload de domínio; `forbidden` vira 403, `rate_limited` vira 429, demais `DiceError` continuam 400.

### Gateway de iniciativa

Criar a ação dentro do módulo initiative, sem arquivo novo se couber no `__init__.py` sem passar de cerca de 50 linhas na sessão; se não couber, criar `backend/app/modules/initiative/gateway.py` e exportar `InitiativeGateway` pelo pacote.

Método:

```python
async def next_turn(
    self,
    actor: Actor,
    *,
    idempotency_key: str | None = None,
) -> dict[str, int | None]:
    ...
```

Ordem obrigatória:

1. Se `actor.role != "gm"`, erro `forbidden` com status 403. Não avança turno, audita `error`.
2. Idempotência igual à do dice, ação `initiative_next`, args `{}`.
3. Chama `InitiativeState.next_turn()`.
4. Grava idempotência quando houver chave.
5. Broadcast para todos: `{"type": "initiative.updated", "turn": turn, "entries": [entry.model_dump() for entry in state.list()]}`.
6. Audita `ok` com `result_ref=f"turn:{turn}"`.

REST `POST /api/modules/initiative/next` passa a chamar o gateway com ator web. Leitura `GET /entries` não muda. `add` e `remove` continuam REST GM-only e sem broadcast nesta fase; broadcast deles entra na F2.

### Tools MCP

`VttTools` vira serviço de aplicação testável com ator explícito. O adaptador MCP registrado no servidor é quem lê `get_access_token()` e monta o `Actor`.

Assinaturas públicas das tools:

```python
async def dice_roll(
    formula: str,
    visibility: Literal["public", "gm_only"] = "public",
    idempotency_key: str | None = None,
) -> RollEnvelope: ...

async def initiative_list() -> dict[str, object]: ...

async def initiative_next(
    idempotency_key: str | None = None,
) -> dict[str, int | None]: ...
```

Regras:

- `list_tools` continua retornando exatamente `dice_roll`, `initiative_list`, `initiative_next`.
- Schema de `dice_roll` não contém `author` nem `seed`.
- `initiative_list` exige identidade válida, mas aceita `gm` e `player`. Não audita leitura.
- `dice_roll` com `visibility="gm_only"` e papel `player` retorna `is_error=True` com texto contendo `forbidden`. Não é 403 HTTP porque a autenticação passou; a autorização da tool falhou.
- `initiative_next` com papel `player` retorna `is_error=True` com texto contendo `forbidden` e não avança turno.
- Token ausente ou inválido continua HTTP 401 antes da tool.
- Token válido sem scope `vtt:access` continua barrado pelo SDK antes da tool.
- `Client(server)` em memória sem HTTP: `list_tools` funciona; chamada mutável retorna erro `forbidden` por identidade ausente. Testes de comportamento usam ator explícito no serviço ou HTTP com `TestClient`.

## Sessões

### S01: ator e erro de ação

Arquivos: `backend/app/core/actors.py`, `backend/tests/test_actors.py`.

Criar `Actor`, `ActionError` e helpers pequenos para montar ator MCP, REST e WS sem importar módulos de domínio. Testar campos, `rate_key` MCP e payload de erro.

### S02: registro de clientes na config

Arquivos: `backend/app/config.py`, `backend/tests/test_config.py`.

Adicionar modelo de cliente MCP e campo `mcp_tokens`. Validar regex, hash, duplicidades e conflito com legado. Testar JSON válido, hash inválido, cliente duplicado com papel diferente, assento duplicado e conflito legado.

### S03: verificador MCP com identidade

Arquivos: `backend/app/modules/mcp/auth.py`, `backend/tests/test_mcp_auth.py`.

Trocar verificador de token único por verificador de registro, mantendo legado como entrada sintética. Retornar scopes `vtt:access`, `role:<role>` e `seat:<seat_id>`. Testar gm, player, token errado, registro vazio, legado e rotação com dois hashes.

### S04: servidor MCP exige scope comum

Arquivos: `backend/app/modules/mcp/server.py`, `backend/tests/test_mcp_app.py`.

`build_server` passa a receber o verificador ou a lista de clientes já validada, não só `token: str`. `required_scopes=["vtt:access"]`. Testar que player autentica no `initialize` e que token inválido continua 401.

### S05: auditoria persistente

Arquivos: `backend/app/core/audit.py`, `backend/tests/test_audit.py`.

Implementar store SQLite e memória, `start`, `finish` e leitura para teste. Testar ciclo `started` para `ok`, erro, replay e ausência de token nos campos.

### S06: idempotência persistente

Arquivos: `backend/app/core/idempotency.py`, `backend/tests/test_idempotency.py`.

Implementar store SQLite e memória, hash de chave e request, expiração e conflito. Testar replay igual, conflito, expiração e isolamento por cliente e ação.

### S07: wiring dos serviços core

Arquivos: `backend/app/main.py`, `backend/tests/test_app.py`.

Criar `app.state.audit_log` e `app.state.idempotency` antes de montar módulos. Testar presença no app e health inalterado.

### S08: gateway de dice sem idempotência

Arquivos: `backend/app/modules/dice/gateway.py`, `backend/tests/test_dice_gateway.py`.

Implementar autorização `gm_only`, rate limit por `rate_key`, chamada ao `DiceService`, broadcast e auditoria. Testar player barrado, gm privado só para gm, público para todos e estouro de rate limit.

### S09: idempotência no gateway de dice

Arquivos: `backend/app/modules/dice/gateway.py`, `backend/tests/test_dice_gateway.py`.

Adicionar replay e conflito ao gateway. Testar retry sem nova rolagem, sem novo broadcast, sem consumir rate limit e conflito com fórmula diferente.

### S10: REST e WS de dice pelo gateway

Arquivos: `backend/app/modules/dice/__init__.py`, `backend/tests/test_dice_ws.py`.

Registrar `app.state.dice_gateway`, exportar `DiceGateway` pelo pacote e delegar REST e WS. Testar REST público com broadcast, REST `gm_only` player 403, REST rate limit 429 e WS preservando `dice.error`.

### S11: gateway de iniciativa

Arquivos: `backend/app/modules/initiative/__init__.py`, `backend/tests/test_initiative.py`.

Implementar `next_turn` com ator, autorização, idempotência, auditoria e broadcast. Se passar do tamanho da sessão, parar e pedir divisão antes de criar arquivo novo fora do plano. Testar player barrado, gm avança, replay não avança duas vezes e broadcast contém turno e entradas.

### S12: REST de iniciativa pelo gateway

Arquivos: `backend/app/modules/initiative/__init__.py`, `backend/tests/test_initiative.py`.

Delegar `POST /next` ao gateway com ator web. Testar player 403, gm avança e broadcast observado por cliente WS de teste ou hub falso injetado no estado do app.

### S13: serviço de tools com ator explícito

Arquivos: `backend/app/modules/mcp/tools.py`, `backend/tests/test_mcp_tools.py`.

`VttTools` passa a receber gateways e estado de iniciativa. Métodos internos recebem `Actor`. Remover `author` e `seed`. Testar author igual ao `client_id`, player barrado em `gm_only`, player lista iniciativa e player não avança turno.

### S14: adaptador MCP lê identidade do SDK

Arquivos: `backend/app/modules/mcp/server.py`, `backend/tests/test_mcp_tools.py`.

Registrar funções adaptadoras com schema público fechado, lendo `get_access_token()` e montando `Actor`. Testar schema sem `author` e sem `seed`, `list_tools` com três tools e chamada em memória sem identidade falhando fechada.

### S15: wiring MCP com gateways

Arquivos: `backend/app/modules/mcp/__init__.py`, `backend/tests/test_mcp_app.py`.

Módulo MCP passa a depender de `dice` e `initiative`, mas consome `app.state.dice_gateway` e o gateway de iniciativa exportado pelo pacote. Testar HTTP com token player e gm, legado funcionando e módulo desabilitado retornando 404.

### S16: integração broadcast e rate limit MCP

Arquivos: `backend/tests/test_mcp_app.py`, `backend/tests/test_ws_hub.py`.

Teste de integração: cliente WS humano conectado, agente MCP rola público e humano recebe `dice.result`; agente player tenta `gm_only` e humano não recebe; estouro de rate limit MCP retorna erro e não grava rolagem extra.

### S17: documentação

Arquivos: `README.md`, `docs/ARCHITECTURE.md`.

Documentar `VTT_MCP_TOKENS`, geração de token e hash, legado, rotação, revogação, schema novo, auditoria e idempotência. Atualizar arquitetura com gateways e stores core. Não documentar token de exemplo real.

### S18: roadmap e fechamento

Arquivos: `docs/ROADMAP-AGENTES.md`, `docs/specs/0003-identidade-auditoria-caminho-unico.md`.

Marcar F1 como implementada somente depois da suíte verde e do teste manual com cliente MCP real. Registrar desvios, se houver, como errata. Rodar backend completo e, se houver frontend tocado por engano, parar e reportar.

## Critérios de pronto

- `uv run --directory backend pytest` verde, sem reduzir cobertura das correções anteriores.
- Token `player` autentica, lista iniciativa, rola público e recebe erro `forbidden` em `dice_roll` com `visibility="gm_only"`.
- Token `gm` rola `gm_only` e avança iniciativa.
- Envelope MCP tem `author == client_id`, mesmo se o cliente tentar mandar `author` extra; schema nem expõe o campo.
- Humano WS recebe `dice.result` de rolagem MCP pública e de rolagem REST pública.
- Rolagem `gm_only` só chega a WS com papel `gm`.
- Rate limit estourado via MCP retorna erro `rate_limited` e não cria record novo.
- Retry MCP com mesma `idempotency_key` e mesmos args devolve o mesmo envelope ou turno, sem novo broadcast.
- Mesma chave com args diferentes retorna conflito.
- Auditoria contém `client_id`, `seat_id`, papel, ação e resultado; busca pelo token puro nas linhas gravadas não encontra nada.
- Rotação com dois hashes do mesmo cliente funciona; remover um hash e reiniciar revoga aquele token.
- `VTT_MCP_TOKEN` legado continua funcionando sozinho e falha o startup se combinado com `VTT_MCP_TOKENS`.
- Cliente MCP real conecta, lista as três tools e rola dados com o novo schema.

## Riscos e limites

- Configuração JSON em `.env` é menos amigável que UI, mas evita endpoint de emissão de credencial antes do OAuth da F5.
- Auditoria e idempotência em SQLite seguem o modo local-first. URL não SQLite usa memória e perde histórico ao reiniciar, igual aos fallbacks atuais.
- Um worker por container é premissa do lock de idempotência e do rate limiter em memória.
- `seat_id` ainda não liga o agente a uma ficha ou token de cena. Isso é F3 e F4.
- Chat continua fora. Quando entrar na F2, conteúdo de chat já nasce como entrada não confiável para agente.

## Fechamento

- **Suíte backend:** 234 testes passando.
- **Teste manual OpenCode aprovado (2026-12-23):**
  - GM (`agente-gm`): listou 3 tools com schema novo sem `author`/`seed`; `dice_roll` público (id 36); replay com mesma `idempotency_key` devolveu id 36; `dice_roll` `gm_only` (id 37); `initiative_next` levou turno 0 → 1 com replay devolvendo turn 1 sem avançar.
  - Player (`agente-jogador`): `dice_roll` público (id 38) com `author="agente-jogador"`; `gm_only` retornou `forbidden`; `initiative_list` ok; `initiative_next` retornou `forbidden`.
- **Desvios aceitos:** `docs/ARCHITECTURE.md` foi condensado na S17 (seções Pipeline de build, Fluxo de dados típico e Extensibilidade removidas; conteúdo coberto por README, roadmap e fluxo via gateways); seção Servidor MCP do README ficou como subseção de Configuração.
- **Dívida fora de escopo:** UI de iniciativa cortada na viewport, adicionar entrada inacessível pela tela; validação manual usou REST para criar entradas.
