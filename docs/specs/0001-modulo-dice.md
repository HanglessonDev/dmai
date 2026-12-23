# Spec 0001 — Módulo de dados (dice)

**Status:** Aprovado e implementado em 2026-12-21 — F1–F4 concluídas (backend, histórico, verificação, animação 2D determinística); 3D adiado
**Autor:** sessão de planejamento
**Data:** 2026-12-21
**Substitui:** nada
**Relacionado:** ADR 0001 (arquitetura modular), ADR 0002 (deploy e frontend)

> Histórico: este documento foi escrito como proposta em 2026-12-21 e aprovado com as
> respostas Q1–Q10 da seção 13. A implementação cobre F1–F4; o renderer 3D foi adiado e
> sai do escopo v1.

---

## 1. Contexto

O VTT precisa de rolagem de dados com resultado **confiável** (o servidor decide, o
cliente não pode mentir), **exibição em texto simples** (a fonte de verdade visível) e,
opcionalmente, **animação 3D**.

O projeto já tem:

- `frontend/src/lib/dice.js` — parser/rolador local de `NdM±K` (spike, só no cliente);
- `frontend/src/lib/components/DiceBar.svelte` — botões d4–d100 + input de expressão;
- `frontend/src/App.svelte` — `handleRoll()` envia `{"type":"roll","expression":...}`
  via WS e adiciona uma mensagem local no chat;
- backend com `EventDispatcher` por `type`, `Hub` de broadcast e registry de módulos;
- **nenhum** handler de `roll` no servidor (a mensagem é ignorada hoje).

Ou seja: a UI existe, o resultado é local e descartável, e o servidor não participa.

## 2. Objetivo

Um módulo de dados **server-authoritative**, com histórico persistido e verificável,
consumível por qualquer outro módulo (combate, ficha, iniciativa) sem passar pela UI.

## 3. Não-objetivos (v1)

- Autenticação/identidade real de jogador (hoje o nome é declarado pelo cliente, como no
  chat). Campo `player_id` fica reservado.
- Macros, aliases e "roll templates".
- Commit-reveal de rolagens (a privacidade `gm_only` já existe via papel de GM).
- Física 3D fiel/realista. Animação é decoração; o número vem do servidor.
- Substituir o parser do astragal por um próprio.

## 4. Fatos verificados (2026-12-21)

Correções em relação ao que foi dito antes nesta conversa:

| Alegação anterior | Verificado |
|---|---|
| astragal é AGPL-3.0 | **MIT** (`license_expression: MIT`, repo `croese/astragal`) |
| roda no Python do projeto (3.12) | **exige Python ≥ 3.13** (`requires_python`); projeto subiu para 3.13.12 em 2026-12-21 (Q1) |
| — | astragal **0.1.0**, 1 mantenedor, API 0.x pode quebrar em minor |
| — | `@planarally/dice` 0.9.1, **MIT**, Babylon 9 + Havok, feito para VTT (PlanarAlly) |
| — | `@3d-dice/dice-box` 1.1.4, **MIT**, Babylon 5.57 fixo, exige copiar assets no install |
| — | `Roller()` **não** carrega packs; usar `astragal.packs.load_shipped(nome)` para os 7 de `SHIPPED` (`pbta`, `fitd`, `fate`, `cofd`, `sr`, `genesys`, `wildsea`) |
| — | `Roller(max_dice=1000)` já recusa >1000 dados (`RollError`), mas **não** limita faces (`1d1000000` passa) |
| — | erros de sintaxe trazem `.message`, `.formula`, `.position` (0-based); erros de execução são `RollError` |

Consequências: bump de Python é **pré-requisito**; a lib fica atrás de um adapter para
permitir troca; nenhuma lib 3D aceita "mostre o valor X" (ver §8).

Record real (sondado com `astragal 0.1.0`, seed `"demo"`):

```json
{
  "format": "astragal-record/1",
  "formula": "4d6kh3",
  "result": { "counters": { "total": 8 }, "outcomes": {} },
  "dice": [
    { "die": "d6", "index": 3, "face": "4", "dropped_by": null },
    { "die": "d6", "index": 1, "face": "2", "dropped_by": null },
    { "die": "d6", "index": 1, "face": "2", "dropped_by": null },
    { "die": "d6", "index": 1, "face": "2", "dropped_by": "kh" }
  ],
  "seed": "demo",
  "generator": "sha256-ctr/1",
  "library_version": "0.1.0",
  "packs": { "core": "0.1.0" }
}
```

Detalhes que a spec supunha errado: `face` é **string** (`"4"`), `index` é o índice
0-based da face, `dropped_by` é `null` ou o operador (`"kh"`), `result` traz `counters`
(nomes variam: `total`, `successes`) e `outcomes` (string ou bool), `packs` é dict
`{nome: versão}` e a versão da lib é `library_version`. Com pack: `2d6+1 pbta` →
`{"total": 7}`, `{"pbta.tier": "weak hit"}`; `8d10 cofd` → `{"successes": 0}`,
`{"cofd.tier": "failure", "cofd.chance": false}`.

## 5. Fronteiras: três peças, não uma

Pergunta que originou a spec: *"o módulo que rola é o mesmo que exibe?"* — **não**.

```
┌──────────────────────────┐        ┌───────────────────────────┐
│ BACKEND                  │        │ FRONTEND                  │
│ modules/dice (domínio)   │        │ dice UI (apresentação)    │
│ - valida expressão       │  WS    │ - DiceBar (input/botões)  │
│ - rola (astragal)        │◄──────►│ - RollFeed (texto)        │
│ - persiste + verifica    │  REST  │ - DiceTray2D (CSS)        │
│ - expõe API p/ módulos   │        │ - DiceTray3D (opcional)   │
└──────────────────────────┘        └───────────────────────────┘
```

1. **`backend/app/modules/dice/`** — dono da verdade. Não sabe de UI.
2. **Frontend dice UI** — não sorteia nada; envia expressão, renderiza o record.
3. **Renderer 3D** — plugável, lazy, descartável. Se falhar, cai para texto/2D.

O contrato entre 1 e 2 é o protocolo WS/REST da §6. Nenhum import cruzado.

## 6. Backend

### 6.1 Contrato do módulo

```python
# backend/app/modules/dice/__init__.py
module = Module(
    name="dice",
    version="0.1.0",
    depends_on=(),                      # folha: nenhum outro módulo necessário
    provides=("dice",),
    register=register,
    ui_slots={"bottom_bar": "dice-bar", "right_panel": "roll-feed", "ws": "dice"},
)
```

Arquivos previstos:

```
backend/app/modules/dice/
├── __init__.py     # Module + register(app): rotas, handlers WS, app.state.dice
├── ports.py        # DiceEngine (Protocol), EngineError, VerifyResult — contrato do domínio
├── service.py      # DiceService: roll/history/verify (API pública p/ outros módulos)
├── engine.py       # adapter do astragal (único arquivo que importa astragal)
├── models.py       # RollEnvelope, DiceError, enums de visibility
├── store.py        # persistência (SQLite) — dona da tabela dice_rolls
└── limits.py       # guardas de abuso (expressão, contagem, rate limit)
```

### 6.2 API de código (para outros módulos)

Registrada em `app.state.dice`:

```python
class DiceService:
    def roll(
        self,
        expr: str,
        *,
        author: str,
        visibility: Visibility = Visibility.PUBLIC,
        seed: str | None = None,       # só para testes/replay; produção = secrets
    ) -> RollEnvelope: ...

    def history(self, *, limit: int = 50, before_id: int | None = None) -> list[RollEnvelope]: ...

    def verify(self, roll_id: int) -> VerifyResult: ...
```

Uso por outro módulo (ex.: combate), sem tocar em WS:

```python
roll = app.state.dice.roll("1d20+5", author="sistema:combate")
await app.state.hub.broadcast({"type": "dice.result", "roll": roll.model_dump()})
```

`seed` existe porque o astragal é determinístico por seed e isso é o que torna o record
verificável. Em produção o serviço usa `astragal.new_seed()` (32 hex, 128 bits) — **nunca**
seed escolhido pelo cliente. Um `Roller` único, sem seed, é reutilizado entre rolagens
(sem seed no `Roller`, cada `roll_record` sorteia a própria seed).

### 6.3 REST

| Método | Rota | Uso |
|---|---|---|
| `POST` | `/api/modules/dice/roll` | rolar (ferramentas/testes; mesma semântica do WS; `gm_only` exige papel de GM) |
| `GET` | `/api/modules/dice/rolls?limit=50&before_id=` | histórico (reconexão, F5); jogador não recebe `gm_only` |
| `GET` | `/api/modules/dice/rolls/{id}` | um record (`gm_only` = 404 para jogador) |
| `GET` | `/api/modules/dice/rolls/{id}/verify` | re-roda com a seed e compara (`gm_only` = 404 para jogador) |
| `GET` | `/api/modules/dice/packs` | packs do astragal carregados |

### 6.4 WebSocket

Eventos com namespace por ponto (o dispatcher atual roteia por `type`; `dice.roll` é só
uma string).

Cliente → servidor:

```json
{"type": "dice.roll", "request_id": "c-7f3a", "expr": "2d6+1", "visibility": "public"}
```

Servidor → todos (inclusive quem pediu):

```json
{
  "type": "dice.result",
  "request_id": "c-7f3a",
  "author": "Ana",
  "visibility": "public",
  "roll": { "id": 42, "formula": "2d6+1", "counters": { "total": 8 }, "summary": "2d6+1 → 8", "...": "..." }
}
```

Servidor → só quem pediu (erro):

```json
{"type": "dice.error", "request_id": "c-7f3a", "code": "invalid_formula",
 "message": "unknown operator 'kj', did you mean 'kl' or 'kh'?", "position": 3}
```

Códigos: `invalid_formula`, `too_many_dice`, `expression_too_long`, `rate_limited`,
`module_disabled`, `internal`.

Mapeamento vindo do astragal: `FormulaSyntaxError` (inclui `FormulaCheckError`) →
`invalid_formula` com `position = exc.position` (0-based; ex.: `4d6kj3` → 3);
`RollError` com "more than 1000 dice" → `too_many_dice`; `RollError` restante →
`invalid_formula` sem `position`.

Regras: erro **não** é broadcast; `request_id` é ecoado para casar UI; o record enviado é
o mesmo que foi persistido (sem pós-processamento). Com `visibility: "gm_only"`, só
conexões com papel de GM recebem `dice.result` (broadcast do Hub filtrado por papel) e
só o GM pode enviar o pedido; jogador recebe `dice.error` `invalid_visibility`.

### 6.5 Record (envelope)

```python
class RollEnvelope(BaseModel):
    id: int
    created_at: datetime             # UTC
    author: str                      # nome declarado (v1), máx. 80
    visibility: Literal["public", "gm_only"]
    formula: str                     # "4d6kh3"
    counters: dict[str, int]         # ex.: {"total": 8} ou {"successes": 2}
    outcomes: dict[str, str | bool]  # ex.: {"pbta.tier": "weak hit"}
    summary: str                     # "4d6kh3 → 16" — derivado, para UI
    dice: list[DieView]              # {die: "d6", index: 3, face: 4, dropped_by: "kh" | None}
    seed: str                        # publicado após a rolagem
    generator: str                   # "sha256-ctr/1"
    library_version: str             # "0.1.0"
    packs: dict[str, str]            # {"core": "0.1.0", "pbta": "0.1.0"}
    record: dict                     # JSON astragal-record/1 intacto — fonte de verdade
```

`record` é o JSON `astragal-record/1` **intacto** (é o que `verify()` consome), com as
chaves reais mostradas na §4. Os campos normalizados mapeiam 1:1: `face` (string no
record) vira `int` em `DieView`; `index` (0-based) é o índice da face e alimenta
diretamente o 2D/3D; `dropped_by` é `null` ou o operador que descartou o dado. Se algo
divergir, o record vence.

### 6.6 Persistência

Primeira persistência real do projeto (hoje só `database_url` no Settings, sem camada de
DB). Proposta mínima, dona da tabela, sem ORM e sem framework de migração:

```sql
CREATE TABLE IF NOT EXISTS dice_rolls (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at        TEXT    NOT NULL,            -- ISO-8601 UTC
  author            TEXT    NOT NULL,
  visibility        TEXT    NOT NULL DEFAULT 'public',
  formula           TEXT    NOT NULL,
  counters_json     TEXT    NOT NULL,
  summary           TEXT    NOT NULL,
  record_json       TEXT    NOT NULL,
  library_version   TEXT    NOT NULL,
  verified          INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS dice_rolls_created_at ON dice_rolls(created_at DESC);
```

`aiosqlite`, caminho derivado de `settings.database_url`. Se o `database_url` não for
SQLite, o módulo cai para ring buffer em memória (200 records) e loga aviso — não bloqueia
o boot. Migração para SQLAlchemy fica para quando houver um segundo módulo com dados.

### 6.7 Guardas de abuso (antes do astragal)

| Guarda | Limite | Lib já cobre? |
|---|---|---|
| tamanho da expressão | 200 caracteres | não |
| dados por rolagem | 100 | parcial: `max_dice=1000` (nosso é mais estrito) |
| faces por dado | 1000 | **não** — `1d1000000` passa |
| termos (`+`/`-`) | 20 | não |
| rate limit por conexão | 10 rolagens / 10 s (token bucket) | não |
| tamanho do record persistido | 64 KB | não |

Medido: `100d6` → 1,4 ms / 6,2 KB de record; `1000d6` → 13 ms / 60 KB; `1001d6` →
`RollError("formula rolls more than 1000 dice")` em 0,1 ms. As guardas são nossas,
independentes da lib, e com 100 dados o record fica ~6 KB (folga confortável no WS e no
SQLite).

### 6.8 Configuração

| Variável | Padrão | Uso |
|---|---|---|
| `VTT_ENABLED_MODULES` | `initiative,dice` | ativar o módulo |
| `VTT_DICE_MAX_DICE` | `100` | guarda |
| `VTT_DICE_RATE_LIMIT` | `10/10s` | guarda |
| `VTT_DICE_3D` | `auto` | `off`/`on`/`auto` (frontend lê via `/api/config`) |

## 7. Frontend

### 7.1 Componentes

| Arquivo | Papel |
|---|---|
| `DiceBar.svelte` (existe) | input + botões d4-d100; envia `dice.roll`; sem RNG local; toggle **“Só para mim”** (`gm_only`) visível só para GM |
| `RollFeed.svelte` (novo) | histórico no painel direito/chat: autor, expressão, dados, total, outcomes, hora; badge “Só para o mestre” em `gm_only` |
| `TopBar.svelte` | seletor de papel (Jogador/Mestre): define senha do Mestre (localhost) ou entra com a senha |
| `lib/stores/auth.svelte.js` (novo) | estado do papel/sessão vindo de `/api/auth/session` (reutilizável por outros módulos) |
| `DiceTray2D.svelte` (novo) | animação CSS de dados que **pousa nos valores do record** |
| `DiceTray3D.svelte` (novo, opcional) | canvas Babylon, lazy, flag `VTT_DICE_3D` |
| `lib/dice-format.js` (novo) | funções puras: `summary(record)`, `diceBreakdown(record)`, `formatTime()` |
| `lib/stores/rolls.svelte.js` (novo) | `$state` do histórico + `applyResult()` |
| `lib/dice.js` (existente) | vira validação **consultiva** de input (UX); nunca produz resultado |

### 7.2 Fluxo

1. usuário digita/clica → `DiceBar` valida localmente (feedback imediato, só sintaxe);
2. envia `{"type":"dice.roll", request_id, expr, visibility}`;
3. `DiceBar` entra em estado "rolando" (spinner no botão, input travado);
4. chega `dice.result` → `rolls.applyResult()` → `RollFeed` + `DiceTray2D`/`3D`;
5. `dice.error` → mensagem no próprio DiceBar (não no chat), input destravado;
6. WS offline → botão desabilitado com tooltip "sem conexão" (não finge rolar).

Reconexão: ao abrir o socket, `GET /rolls?limit=50` popula o feed (o WS não reenvia
histórico). Login/logout de Mestre reabre o WS e recarrega o histórico, porque o papel
é verificado no servidor (cookie HttpOnly) e o feed muda (GM vê `gm_only`; jogador não).

### 7.3 Exibição em texto (fonte de verdade)

```
Ana · 14:32
2d6+1 → 8
d6: 4 + 3   +1
```

- dados descartados em parênteses: `4d6kh3 → 16 · d6: 4 (1) 6 6`;
- outcomes quando existirem: `2d6+1 pbta → 8 (pbta.tier: strong hit)`;
- total em `--vtt-text-xl`, expressão em `--vtt-font-mono`, dados em chips;
- ícone/badge de verificação quando `GET /verify` retorna ok (opcional, fase 2).

### 7.4 2D (v1)

Dados como SVG/CSS (d4, d6, d8, d10, d12, d20, d100), animação 2D determinística de
tumble/land de ~520 ms e pouso no valor **recebido** do record. Sem física, sem RNG,
totalmente determinístico. É o modo padrão.

**Arquivos frontend:** `lib/dice-animation.js`, `lib/components/DiceTray2D.svelte`.

### 7.5 Acessibilidade

- região `aria-live="polite"` anuncia `"2d6+1, total 8"` a cada resultado;
- a animação é curta (~520 ms) e sempre exibida; não depende de `prefers-reduced-motion`
  nem de configuração do navegador/sistema (decisão de produto: usuário não deve precisar
  editar configs para ver a rolagem);
- 3D não está na v1;
- foco volta ao input após erro; `aria-invalid` já usado no componente atual.

## 8. 3D — adiado para o futuro

O renderer 3D foi **adiado para uma fase posterior**. A experiência v1 é texto + animação 2D
determinística (sem física, sem RNG). O custo do 3D (Babylon + Havok WASM + malhas, ~1–2,5 MB
gzip) e os riscos de WebGL/iOS/bateria em mobile motivaram a decisão.

**Decisão:** 3D pode voltar no futuro atrás de flag `VTT_DICE_3D` se necessário, mas não é
bloqueante para a spec v1. A implementação atual (`DiceTray2D.svelte`) usa animação 2D
determinística com keyframes CSS e `requestAnimationFrame`, sem dependência 3D.

### 8.1 Animação 2D determinística (F4 implementado)

A animação é totalmente determinística, gerada pelo código `lib/dice-animation.js`:

- **`rollFrames(face, sides, steps, index)`** — sequência determinística de faces;
  o último quadro é sempre a `face` do record (nenhum intermediário mostra a final);
  sem RNG.
- **`rollPlan(face, sides, index)`** — gera `frames`, `stepMs`, `delay` com stagger de 32ms
  limitado a 14 passos; duração total 520ms (throw 120ms + tumble 260ms + land 140ms);
  spin múltiplo de 360°; start/drift determinísticos por índice.
- **`DiceTray2D.svelte`** — animação cinemática real com keyframes CSS de arremesso/quique/pouso;
  troca de faces via `requestAnimationFrame`; todos os dados exibem **NÚMEROS** (sem pips);
  descartados ficam apagados/riscados; animação sempre exibida (~520 ms, sem depender de
  `prefers-reduced-motion`);
- Orçamento: ~0 KB adicional (código puro, nenhum asset 3D).

**Observação:** 3D físico (Babylon/Havok) foi adiado; a experiência v1 é texto + animação 2D
determinística. O custo (~1–2,5 MB gzip) e riscos de WebGL/iOS/bateria em mobile motivaram
a decisão. 3D pode voltar no futuro atrás de flag `VTT_DICE_3D` se necessário.

### 8.2 Arquivos frontend do módulo dice

```
frontend/src/lib/
├── dice-animation.js     # lógica determinística da animação (F4)
├── dice-animation.test.js # testes vitest (F4)
├── dice.js               # validação consultiva (sem RNG)
├── dice-format.js        # formatação de texto
└── components/
    └── DiceTray2D.svelte # animação 2D (F3/F4)
```

## 9. Testes

Backend (`backend/tests/`):

| Arquivo | Cobre |
|---|---|
| `test_dice_engine.py` | seed fixa → dados conhecidos (known-answer do astragal) |
| `test_dice_limits.py` | expressão longa, 101 dados, rate limit, fórmula inválida |
| `test_dice_ws.py` | `dice.roll` → broadcast idêntico; erro não broadcast |
| `test_dice_store.py` | persiste, lê histórico, sobrevive a restart |
| `test_dice_verify.py` | record íntegro → ok; record editado → falha |
| `test_auth.py` | sessão/papéis do core: setup local, login/logout, cookie adulterado, persistência, bloqueio via host público |
| `test_dice_private.py` | `gm_only` só chega ao GM no WS, REST filtra/404 para jogador, jogador não pode pedir, persiste após restart |

Frontend: `vitest` só nas funções puras de `dice-format.js` (sem testes de componente na
v1). E2E fica para depois.

## 10. Fases e critérios de aceite

**F1 — backend autoritativo + texto** (núcleo)
1. `make test` verde com os testes novos.
2. Dois clientes WS recebem o **mesmo** record para uma rolagem.
3. Nenhum RNG no caminho de resultado do cliente.
4. Fórmula inválida → `dice.error`, sem broadcast, sem 500.

**F2 — histórico e verificação**
5. `GET /rolls` devolve o histórico após reiniciar o servidor.
6. `GET /rolls/{id}/verify` retorna ok para record íntegro e falha para editado.

**F3 — 2D + acessibilidade**
7. Animação pousa exatamente nos valores do record.
8. Animação 2D sempre roda (~520 ms) e `aria-live` anuncia o total.

**F4 — animação 2D determinística**
9. `DiceTray2D.svelte` com animação cinemática 2D (sem física); dados com NÚMERO.
10. Animação sempre visível (~520 ms), sem depender de config de navegador; sem dependência 3D.

## 11. Riscos

| Risco | Mitigação |
|---|---|
| astragal 0.1.0, 1 mantenedor, API 0.x instável | versão pinada; `engine.py` é o único import; testes known-answer; fallback = parser próprio |
| bump para Python 3.13 quebra pymupdf/pymupdf4llm | **verificado em 2026-12-21**: pymupdf publica wheel `cp311-abi3`; `uv sync`, `pytest` 12/12 e `dmai extract --help` rodam no 3.13.12 |
| 3D sem API de valor forçado | spike com snap; se falhar, 3D não entra (2D fica) |
| bundle 3D grande / mobile | lazy + flag + orçamento de 2,5 MB |
| abuso de expressões | guardas da §6.7 |
| divergência cliente/servidor | cliente não calcula resultado; `dice.js` só valida sintaxe |
| seed publicada permite prever rolagens futuras? | não: seed é por rolagem, gerada no servidor; publicar depois não afeta as próximas |

## 12. Segurança e privacidade

- `author` é texto declarado (v1); não usar para permissão.
- Papel de GM no **core** (`app/core/auth.py`, reutilizável por outros módulos):
  senha definida uma vez pela UI no computador do servidor (localhost; mín. 4
  caracteres), hash PBKDF2 no SQLite; login emite cookie HttpOnly assinado (HMAC);
  o papel fica na conexão WS (`Hub.connect(role=...)`).
- `gm_only` exige papel de GM: broadcast só para conexões GM; REST `history`
  filtra e `get`/`verify` respondem 404 para jogador; jogador que tenta pedir
  `gm_only` recebe `invalid_visibility`; a rolagem privada continua privada no
  histórico persistido.
- Seed e record são públicos após a rolagem pública; em `gm_only`, só o GM vê.
- Rate limit por conexão; sem limite global na v1 (instância local).

## 13. Questões (decididas em 2026-12-21)

| # | Questão | Decisão |
|---|---|---|
| Q1 | Bump para Python 3.13 (exigência do astragal)? | **Decidido — feito em 2026-12-21**: `requires-python >= 3.13`, `.python-version` = `3.13.12` (pyenv), `uv.lock` atualizado |
| Q2 | Persistir já em SQLite ou ring buffer na v1? | **SQLite** (`aiosqlite`), tabela do módulo; fallback em memória se `database_url` não for SQLite |
| Q3 | 3D: `@planarally/dice` + snap, fork, ou adiar? | **Adiado**, animação 2D determinística em F4; spike 3D pode voltar no futuro |
| Q4 | `gm_only` na v1? | **Implementado**: exige papel de GM (senha definida via localhost, cookie assinado). Jogador recebe `invalid_visibility` e nunca vê `gm_only` |
| Q5 | Namespace dos eventos WS (`dice.roll`)? | **Sim**, ponto como separador |
| Q6 | Identidade do autor: nome do cliente ou ID de sessão? | Nome declarado pelo cliente (padrão "Jogador"), máx. 80; `player_id` reservado |
| Q7 | Onde o resultado aparece: chat ou painel? | **RollFeed** no painel direito (aba "Rolagens"); chat não duplica a rolagem |
| Q8 | Manter `lib/dice.js`? | Sim, como validação consultiva (nunca resultado; sem RNG no cliente) |
| Q9 | Packs do astragal: todos por padrão? | Todos os 7 de `SHIPPED` via `load_shipped` (o `Roller()` puro não carrega nenhum); sem configuração na v1 |
| Q10 | Retenção do histórico | Tudo; comando de poda depois |
| Q11 | Como identificar o GM (reutilizável p/ outros módulos)? | Camada de core `app/core/auth.py` (senha + cookie HttpOnly assinado + papel no `Hub`); UI no `TopBar`; sem variável de ambiente/config manual |

## 14. Referências

- astragal — README, `docs/cli.md`, `docs/randomness.md` (MIT, 0.1.0, Python ≥ 3.13)
- `@planarally/dice` — README e `package.json` (MIT, 0.9.1, Babylon 9 + Havok)
- `@3d-dice/dice-box` / `dice-ui` — README e npm (MIT, 1.1.4 / 0.5.2)
- `docs/adr/0001-arquitetura-modular.md` — contrato `Module`, registry
- `docs/ARCHITECTURE.md` — dispatcher, Hub, config
- `docs/pesquisa-vtt-ui-ux.md` — diretrizes de UI
