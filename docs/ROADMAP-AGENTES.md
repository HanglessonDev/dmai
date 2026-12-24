# Roadmap — Agentes no Caverna VTT

## Visão

VTT onde agentes participam como **jogadores/GM (mesa)** e como **desenvolvedores (engenharia)**, não só como assistentes de chat.

---

## Estado atual (spec 0002)

- Servidor MCP Streamable HTTP em `/mcp/`
- Autenticação Bearer por cliente MCP via `VTT_MCP_TOKENS` (hash SHA-256, client_id/seat_id/papel); `VTT_MCP_TOKEN` legado só sem registro
- Papel único: todo agente autenticado = GM
- Tools: `dice_roll`, `initiative_list`, `initiative_next`
- Testes em memória (`Client(server)`) e HTTP (`TestClient`)
- Cliente real (OpenCode) já conecta e chama tools

---

## Lacunas conhecidas

| Lacuna | Descrição |
|--------|-----------|
| **(a) Caminho MCP bypassa rate-limit/WS/gm_only** | **Resolvida na F1 (spec 0003):** `VttTools.dice_roll` chama `DiceService.roll` direto ⇒ não passa pelo rate limiter do módulo `dice`, não faz broadcast no hub WS (mesa humana não vê ao vivo), não valida papel GM para `visibility="gm_only"`. |
| **(b) `author` é argumento livre** | **Resolvida na F1 (spec 0003):** Agente pode se passar por outro nome; não há identidade derivada do token. |
| **(c) Token único = GM, sem identidade/assento/auditoria** | **Resolvida na F1 (spec 0003):** Não dá para distinguir agentes, não há log de quem fez o quê, não há rotação de token. |
| **(d) Sem chat/cena/fichas/histórico/verify via MCP** | Faltam tools para ações de mesa além de rolar dados e iniciativa. |
| **(e) MCP request/response sem eventos/turnos** | Não há `events_since`, polling ou subscriptions; agente não sabe quando é a vez dele. |
| **(f) Sem idempotência/quotas** | **Parcialmente resolvida na F1:** idempotência entregue; quotas seguem na F5. Mesma chamada repetida cria records duplicados; sem limites de custo/taxa por agente. Idempotência entra na F1; quotas na F5. |
| **(g) Deploy remoto sem OAuth/TLS/allowed hosts** | allowlist padrão do SDK só permite localhost; fase 2 cuida disso. |

> **Nota operacional:** Dívida observada fora do escopo da F1: painel de iniciativa da UI fica cortado na viewport e o formulário de adicionar fica inacessível; backend/API validados manualmente via REST. Corrigir na frente de UI/F2.

---

## Fases propostas (spec 0003+)

> **Nada disso está implementado ainda.**  
> Lacuna **(a)** entra na **spec 0003 F1**.

### F1 — Identidade / Auditoria / Caminho único (implementada — spec 0003)
Status: implementada e validada com cliente MCP real (OpenCode) em 2026-12-23; ver fechamento na spec 0003.
- Tokens por agente/papel/assento (`gm` | `player`), `author` derivado do token (não argumento).
- `gm_only` validado no servidor MCP (igual ao WS/REST).
- Rate limit + broadcast WS no caminho MCP e no REST de rolagem: caminho único de verdade, com a orquestração (papel, rate limit, broadcast) numa camada compartilhada por WS/REST/MCP, não duplicada em cada adapter. Inclui broadcast de `initiative_next`.
- Idempotência: chave por `client_id` + tool + chave do cliente; retry de `dice_roll` devolve o mesmo envelope e retry de `initiative_next` avança uma vez só.
- Log de auditoria (quem/quando/o quê), gravando `client_id`, nunca o token/segredo.
- Rotação de token / revogação.

### F2 — Ações de mesa
- `initiative_add`, `initiative_remove`
- `chat_send`, `chat_history` (conteúdo de chat já nasce marcado como entrada não confiável pro agente; defesa completa contra prompt injection segue na F5)
- `rolls_history`, `rolls_verify`
- Broadcast para o hub WS (humanos veem ação do agente em tempo real).

### F3 — Estado de jogo e Resources
- Cena / tokens / fichas (HP, condições, inventário).
- Resources MCP read-only: `vtt://scene`, `vtt://character/{id}`.
- Fog-of-war filtrado por papel (GM vê tudo, jogador vê só o seu).
- Prompts MCP (templates: "descreva seu turno", "narre consequência").

### F4 — Turnos e Eventos
- `events_since` / polling ou subscriptions (SSE/WebSocket no MCP).
- Protocolo de turno: ator atual, ações legais, timers.
- Seats persistentes (agente GM vs agente jogador vs humanos).

### F5 — Remoto / Segurança
- OAuth real + TLS + allowed hosts / CORS configurável.
- Least privilege (tokens `player` não fazem `gm_only`).
- Defesa contra *prompt injection* (chat e conteúdo de personagem são entrada **não confiável**).
- Separar MCP de jogo (runtime) do MCP de dev (repo/testes/issues, read-only/sandbox; **nunca** shell/DB de prod no mesmo token).
- Quotas / custos por agente.

---

## Critérios de pronto por fase

| Fase | Critérios verificáveis |
|------|------------------------|
| **F1** | Cumprido: - Testes: token `player` recebe 403 em `dice_roll` com `visibility="gm_only"`; token `gm` passa.<br>- Broadcast WS observado: `dice.result` chega a conexões WS humanas quando agente rola via MCP.<br>- Rate limit do módulo `dice` aplicado também a chamadas MCP (teste de estouro).<br>- `author` no envelope = `client_id` do token (não argumento).<br>- Log de auditoria gravado (arquivo/DB) com `client_id`, tool, args, resultado (nunca o token).<br>- Retry idempotente de `dice_roll`/`initiative_next` não duplica record nem turno. |
| **F2** | - `initiative_add/remove` persistem e broadcast `initiative.updated`.<br>- `chat_send` grava e broadcast `chat` (humano vê mensagem do agente).<br>- `rolls_history`/`rolls_verify` devolvem mesmo envelope da REST.<br>- Testes de integração cobrindo fluxo agente→WS→humano. |
| **F3** | - Resources `vtt://scene` e `vtt://character/{id}` listados e legíveis via MCP.<br>- Ficha expõe HP/condições/inventário; fog-of-war filtra por papel do token.<br>- Prompt `describe_turn` invocável e retorna texto. |
| **F4** | - `events_since(cursor)` devolve eventos novos (turnos, rolls, chat, initiative).<br>- Protocolo de turno: `current_actor`, `legal_actions`, `timer` expostos via tool/resource.<br>- Seats: agente GM e agente jogador coexistem com humanos; troca de turno respeita seats. |
| **F5** | - OAuth funcional (client credentials / authorization code) com `issuer_url`/`resource_url` reais.<br>- TLS em produção; `allowed_hosts` configurável.<br>- Pentest básico: prompt injection em chat/ficha não executa código no servidor.<br>- MCP de dev isolado (read-only, sem DB prod, sem shell).<br>- Quotas por token (ex.: 100 tools/min, 10 MB/dia). |

---

## Riscos / Princípios

- **Domínio como fonte única de verdade** — toda ação REST/WS/MCP passa pelo mesmo serviço (`DiceService`, `InitiativeState`, futuro `SceneService`, `ChatService`).
- **Outputs estruturados** — já usamos `RollEnvelope`; manter para novas tools/resources.
- **Validação no domínio, não confiar no cliente** — `gm_only`, rate limit, visibilidade, fog-of-war são enforçados no servidor.
- **Reversibilidade** — módulo `mcp` sai com `VTT_ENABLED_MODULES` (ADR 0001).
- **Segurança por camadas** — token estático → tokens por papel → OAuth; nunca pular etapa.
- **Observabilidade** — log de auditoria + métricas (latência, erros, taxa por agente) desde F1.
