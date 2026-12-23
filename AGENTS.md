# AGENTS.md — Guia para orquestradores (Caverna VTT)

Este documento orienta **agentes orquestradores** que trabalham neste repositório.
Regras globais do ambiente (git flow, reflection, Memorix, orquestração) continuam
valendo; aqui fica o que é específico do dmai e o que já foi aprendido na prática.

Leia também, conforme a tarefa: `README.md`, `docs/ARCHITECTURE.md`,
`docs/DEVELOPMENT.md`, `docs/ROADMAP-AGENTES.md`, a spec em `docs/specs/` e o
`git log`/`git status` (são a fonte de verdade do estado atual).

---

## 1. Visão e mapa do repositório

- **Produto:** Caverna VTT — Virtual TableTop local-first, monólito modular.
- **Backend:** FastAPI em `backend/app/` (Python 3.13, `uv`), testes em `backend/tests/` (pytest).
- **Frontend:** Svelte 5 + Vite em `frontend/src/` (tema Caverna), testes vitest
  (`frontend/src/**/*.test.js`).
- **Docs:** MkDocs Material em `docs/` (`mkdocs.yml`), build em `site/` (gitignored).
- **Módulos internos:** `backend/app/modules/{initiative,dice,mcp}/`, contrato
  `Module` em `app/core/registry.py` (ADR 0001). Config em `backend/app/config.py`
  (prefixo de ambiente `VTT_`).
- **MCP:** `backend/app/modules/mcp/` expõe servidor MCP Streamable HTTP em `/mcp/`
  (spec 0002). Visão/fases futuras em `docs/ROADMAP-AGENTES.md`.
- **Specs:** `docs/specs/0001-modulo-dice.md`, `docs/specs/0002-servidor-mcp.md`.
  Features novas seguem o padrão de spec decomposta em sessões `Sxx` com arquivos,
  âncoras e comando de verificação próprios.

Estado em 2026-12-23: spec 0002 implementada na branch `task-servidor-mcp`
(não mergeada na `main`). Próxima spec proposta: 0003 (F1 do roadmap — identidade,
auditoria, `gm_only`, rate limit e broadcast WS no caminho MCP). Nada de F1–F5
está implementado ainda.

---

## 2. Fluxo de trabalho agentico (orquestrador)

1. **Planejar antes de despachar:** escopo, arquivos exatos, critérios de
   aceitação, comandos de verificação. Ler a spec/arquivos relevantes.
2. **Delegar trabalho mecânico:** usar `builder/nemotron-ultra` para sessões
   bem especificadas (implementar Sxx, ajustes de teste/doc/config). Usar
   `explorer/inkling-mini` para scouts somente-leitura. O orquestrador guarda
   julgamento, arquitetura, integração, git e validação. Para tarefas triviais de
   alto risco de confusão (ex.: este guia), o dono pode pedir para fazer direto.
3. **Um escopo por dispatch:** cada builder recebe **apenas** os arquivos que pode
   criar/alterar, os que não pode tocar, os gotchas conhecidos, o comando exato de
   verificação e o formato de resposta.
4. **Paralelizar somente escopos disjuntos:** sessões com dependência ou arquivos
   compartilhados são sequenciais. Respeitar as regras/limites de API do ambiente
   (ver AGENTS.md global); builders podem rodar em paralelo se não colidirem.
5. **Validar todo DONE no orquestrador:** ler o diff real, conferir arquivos,
   **reexecutar o comando de verificação** e capturar exit code/saída. Nunca aceitar
   "arrumei" sem output real; nunca reportar progresso sem artefato observado.
6. **Limpar artefatos do builder:** remover arquivos órfãos não rastreados (ex.:
   `DONE_REPORT.md`, `backend/test.db`) após inspecionar; encerrar processos de
   smoke (`uvicorn`) e apagar DBs temporários.
7. **Falhou 2x a mesma abordagem?** Parar, carregar o protocolo de `reflection`
   (Halt → Diagnóstico → Pivot → Memória), mudar de estratégia e registrar o
   aprendizado quando houver Memorix disponível.
8. **Memória:** com Memorix disponível, começar pelo brief de projeto e salvar
   gotchas no template `[ERRO]/[CAUSA]/[SOLUCAO]/[EXEMPLO]`. Não salvar o que o
   código/git já mostra. Sem Memorix, registrar gotchas duráveis neste arquivo.

### Template de dispatch para builder

```
Repo: F:\GitHub\Python\dmai (branch task-x). Você implementa APENAS a sessão Sxx
   da spec / esta tarefa pontual. NÃO commite; NÃO rode outras sessões.
Arquivos permitidos: ...
Arquivos proibidos: ...
Faça: (passos numerados, âncoras exatas quando aplicável)
Gotchas: (liste os conhecidos relevantes)
Verificação obrigatória (capture saída real): <comando>
Responda exatamente neste formato curto:
STATUS: DONE ou BLOQUEADO
ARQUIVOS: ...
VERIFICACAO: comandos + saídas reais (código de saída)
DIVERGENCIA: nenhuma ou o que saiu do previsto
APRENDIZADO: 0-2 linhas (ou "nada")
```

Testes vermelhos propositais (TDD por sessão) só são DONE quando falham pelo
motivo esperado.

---

## 3. Git, commits e CHANGELOG

- Trunk curto: branch `task-<assunto>`, merge `--no-ff` na `main`. **Sem commit
  direto na `main`.**
- **Commits, branches e push só com pedido explícito do usuário.** Builders nunca
  commitam, criam branch nem fazem push; o orquestrador é o dono do git.
  Exceção combinada: atualizações triviais do próprio trabalho já concluído (ex.:
  entrada de CHANGELOG, índice de doc) podem ser commitadas direto, sem nova pergunta;
  branch, push e merge continuam exigindo pedido explícito.
- Commit escopado: rodar `git status --short` antes e adicionar só arquivos do
  trabalho atual. Nunca incluir alterações alheias nem aplicar/limpar stash sem
  autorização.
- Mensagens curtas em pt-BR: `feat:`, `fix:`, `test:`, `docs:`.
- **CHANGELOG rastreável:** toda entrada commitada leva o SHA curto real
  (7 caracteres, pego no `git log` no momento do commit/merge — nunca inventar).
  Entradas ficam em `## [Unreleased]` até o merge. O commit que só mexe no
  CHANGELOG normalmente não ganha entrada própria.
- **Line endings (Windows):** blobs no repositório são LF; checkout local vira
  CRLF (`core.autocrlf=true`). Um `\r` solto (fora de `\r\n`) faz o git tratar o
  arquivo como binário (`w/-text`) e o diff vira "arquivo inteiro alterado".
  Se isso acontecer, normalizar o arquivo para LF e confirmar que
  `git diff --stat` mostra só as linhas pretendidas.
- Segredos nunca entram no git: `backend/.env` é ignorado (contém
  `VTT_MCP_TOKEN` local); `backend/.env.example` é versionado e serve de molde.

---

## 4. Comandos de verificação

```bash
# suíte backend (principal)
uv run --directory backend pytest -q

# suíte completa (backend + vitest do frontend)
make test

# docs (rodar na raiz)
mkdocs build --clean

# smoke MCP/uvicorn, se precisar
uv run --directory backend uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Baseline atual (2026-12-23): backend **83 passed**; frontend **24 passed**.
MkDocs `build --clean` sai 0 com exatamente **2 warnings pré-existentes** em
`docs/architecture/overview.md` (links para `adr/...`); `--strict` falha só por
eles. Não "corrigir" esses warnings fora de uma tarefa de docs.

- `site/` é gitignored: valide a página gerada em `site/...` e limpe/ignore.
- Páginas novas em `docs/` só ficam indexadas no plugin `ask-ai` do MkDocs se
  forem listadas em `plugins.ask-ai.sections` no `mkdocs.yml` (e vale linkar em
  `docs/index.md`). O `llms.txt`/`llms-full.txt` do `ask-ai` hoje só traz a seção
  "Arquitetura" — comportamento do plugin, não erro de build.
- PowerShell na raiz do repo; mojibake no console é só exibição — arquivos UTF-8.
- Servidor de smoke não deve ficar solto: encerrar processo (PID/porta 8000) e
  apagar DB temporário ao final.

---

## 5. Gotchas de testes e configuração

- **TestClient:** usar `TestClient(app, base_url="http://localhost:8000")` e
  contexto `with` (o Host padrão `testserver` provoca 421 no SDK MCP).
  Session manager só aceita um `run()` por instância: criar app novo por teste.
- **HTTP MCP:** `/mcp/` exige barra final; `/mcp` responde `307` para `/mcp/`.
  Fluxo real: `initialize` → capturar header `Mcp-Session-Id` →
  `notifications/initialized` → `tools/list` / `tools/call` com `Authorization:
  Bearer <token>` e cabeçalho de sessão; `Accept: application/json, text/event-stream`.
  Sem token, token errado ou `mcp_token=""` ⇒ `401`.
- **Client em memória:** `Client(server, raise_exceptions=False)` ignora HTTP/auth;
  usar só para testar as tools (`dice_roll`, `initiative_list`, `initiative_next`).
- **Settings/ambientação:** `enabled_modules` precisa de `NoDecode` para aceitar
  `VTT_ENABLED_MODULES=a,b` ou JSON no env (pydantic-settings faria JSON-decode
  antes do validator). Testar com `monkeypatch.setenv`.
- **Fixture `make_dice_app(**overrides)`** (em `backend/tests/conftest.py`) usa
  SQLite em `tmp_path`; não usar DB do repo. Fixtures sempre criar app novo.
- **Fronteiras:** só `dice/engine.py` importa `astragal`; só `dice/store.py`
  importa `aiosqlite`; módulo só importa de `app.core`/próprio pacote (ver
  `test_dice_architecture.py`). Registrar dependências via `Module(depends_on, provides)`.

---

## 6. Módulo MCP (spec 0002) — o que existe e o que não existe

Arquivos em `backend/app/modules/mcp/`:

- `auth.py` — `StaticTokenVerifier`: compara Bearer em tempo constante
  (`hmac.compare_digest`); vazio rejeita tudo; token válido = `client_id="mcp-agent"`,
  `scopes=["gm"]`.
- `tools.py` — `VttTools`: `dice_roll` (delega `DiceService.roll`; `DiceError` →
  `ToolError("codigo: mensagem")`), `initiative_list`, `initiative_next`.
- `server.py` — `build_server(token, tools, *, issuer_url=..., resource_url=...)`
  com `MCPServer`, `AuthSettings` (`required_scopes=["gm"]`,
  `validate_token_resource=False`), `add_tool` com nomes explícitos.
- `__init__.py` — `register(app)` lê `settings`, monta
  `streamable_http_app(streamable_http_path="/", json_response=True)` em `/mcp` e
  guarda `app.state.mcp` / `app.state.mcp_session_manager`.
- `main.py` — `mcp.module` em `default_modules()`; lifespan executa
  `session_manager.run()` uma vez se o manager existir.
- Config: `VTT_MCP_TOKEN` (obrigatório; vazio rejeita tudo), `VTT_MCP_ISSUER_URL`
  (`http://localhost:8000`), `VTT_MCP_RESOURCE_URL` (`http://localhost:8000/mcp/`).

**Limitações atuais (não são bugs acidentais; virarão spec 0003):** token único
equivale a GM; `author` é argumento livre; `dice_roll` via MCP chama o serviço
direto e portanto **não passa** pelo rate limiter do módulo dice, não faz broadcast
no hub WS (mesa humana não vê ao vivo) e não valida papel para `gm_only`; sem
chat/cena/fichas/eventos/turnos/idempotência. Detalhes e fases F1–F5 em
`docs/ROADMAP-AGENTES.md`.

### Conectar um cliente MCP local (OpenCode)

1. `backend/.env` local precisa ter `VTT_MCP_TOKEN=<segredo>` (gitignored).
2. Subir o backend (`make dev` ou `uvicorn`) em `127.0.0.1:8000`.
3. Registrar uma vez no config global do OpenCode (fora do repo, para não vazar
   o token): `opencode mcp add caverna --url http://127.0.0.1:8000/mcp/ --header
   "Authorization: Bearer <segredo>"` (em `opencode.jsonc`: `type: "remote"`,
   `oauth: false`, `protocol: "legacy"`, header `Authorization`). Nesta máquina o
   servidor `caverna` já está configurado no config global do usuário.
4. Com o servidor de pé, as tools aparecem no OpenCode via Code Mode
   (`tools.caverna.dice_roll`, `tools.caverna.initiative_list`,
   `tools.caverna.initiative_next`).
5. Ao terminar o smoke, parar o uvicorn; nunca deixar a porta 8000 ocupada.

---

## 7. Fechamento de tarefa/branch

Checklist do orquestrador antes de encerrar/mergear (merge só com pedido):

- [ ] Verificação reexecutada e verde, com saída real colada no relato.
- [ ] `git diff` revisado; sem arquivos órfãos/segredos; `git status --short` só
      com o trabalho atual.
- [ ] Doc/MkDocs atualizado quando o comportamento/arquitetura mudou; build ok.
- [ ] Entradas de CHANGELOG com SHA curto real; commit escopado só com pedido.
- [ ] Processos/DBs de smoke encerrados/limpos.
- [ ] Próximo passo registrado (spec/roadmap) e, em sessões longas, oferecer doc
      de handoff (`handoff`) para a próxima sessão começar por este AGENTS.md.
