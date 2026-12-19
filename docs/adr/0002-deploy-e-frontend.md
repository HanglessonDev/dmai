# ADR 0002 — Modelo de deploy e stack do frontend

- **Status:** Aceito
- **Data:** 2026-12-18
- **Contexto de origem:** pergunta "manter o ecossistema Python, ir para backend local ou para Node/Svelte?"

## Contexto

Antes de começar o spike era preciso travar três eixos que costumam virar reescrita se decididos tarde:

1. **Runtime do backend** — Python/FastAPI vs Node.
2. **Framework do frontend** — vanilla vs Svelte vs React.
3. **Modelo de deploy** — servidor hospedado vs máquina do mestre.

A pergunta original misturava os eixos ("Node ou Svelte?"), o que precisa ser desfeito: **Svelte é frontend, não alternativa a Python**.

Restrições reais de um VTT, independentes de linguagem:

- Conexões WebSocket de longa duração (sala aberta por horas) → **serverless está fora**.
- Estado por sala em memória → múltiplos workers exigem sticky routing ou barramento (Redis pub/sub).
- Assets pesados (mapas, tokens) → disco persistente ou S3-compatível.

## Decisão

1. **Backend continua Python/FastAPI.** Não há troca de runtime.
2. **Deploy local-first, containerizado.** O mesmo artefato roda no PC do mestre (`docker compose up` ou `uvicorn`) e em VPS. Acesso público no modo local via túnel (`cloudflared tunnel --url http://localhost:8000`), sem abrir porta nem IP fixo.
3. **Banco:** SQLite no modo local (escritor único, backup = zipar pasta), Postgres no modo hospedado. Acesso via SQLAlchemy + Alembic para que a troca seja configuração, não código.
4. **Frontend: Svelte 5 + Vite, build estático.** O FastAPI serve `frontend/dist` via `StaticFiles`. **Nenhum Node em produção** — Node só existe no build. Não usar SvelteKit/SSR: VTT é SPA.
5. **O design system é CSS puro** (`frontend/css/*.css`) e sobrevive a qualquer troca de framework.
6. **Sem serverless.** Nada de Vercel/Netlify Functions para o runtime do jogo.

## Alternativas rejeitadas

| Alternativa | Por que foi rejeitada |
|---|---|
| **Backend em Node** | Invalidaria a pesquisa (`st_vtt`, `PlanarAlly` são Python) e o ADR 0001. O módulo `ai_gm` (que reusa `pymupdf` do `dmai`) viraria um segundo serviço, com segundo deploy e IPC. Custo alto, ganho nulo. |
| **SvelteKit com SSR** | VTT é uma SPA atrás de autenticação; SSR não entrega nada e adiciona um servidor Node ao deploy. |
| **Frontend vanilla até doer** | Estado de UI de VTT (seleção, painéis, chat, iniciativa, diff de sync, update otimista) vira emaranhado de `querySelector` na terceira feature. Svelte resolve com reatividade e bundle pequeno. |
| **React** | Funciona, mas bundle maior e mais cerimônia; menos alinhado ao alvo "clean, flat, elegante". |
| **Hospedado desde o início (multi-tenant)** | Otimização prematura: Postgres/S3/Redis antes de existir usuário. O container único cobre os dois modos. |
| **Serverless (Vercel/Netlify)** | WebSocket longo e estado de sala são incompatíveis. |
| **Desktop (Electron/PyInstaller)** | `docker compose up` entrega o mesmo resultado com menos superfície de empacotamento. Reavaliar só se houver demanda por instalador. |

## Consequências

**Positivas**

- Um código, dois modos de operação (local e nuvem) — sem fork.
- Dados na mão do mestre no modo local (argumento de produto contra Roll20).
- LAN com latência zero; backup trivial.
- Frontend moderno sem adicionar runtime Node à produção.
- Design system reaproveitável independentemente do framework.

**Negativas**

- Adiciona toolchain Node **no desenvolvimento** (build do frontend) → mitigação: `dist/` pré-buildado é versionado/shipped; o mestre nunca roda npm.
- Dois bancos suportados (SQLite/Postgres) → mitigação: proibir SQL específico de dialeto; migrações Alembic únicas.
- Modo local depende do PC do mestre estar ligado → mitigação: túnel + documentar VPS como opção; modo assíncrono (play-by-post) fica para depois.

## Regras de implementação (checklist)

- [ ] `frontend/` com Vite + Svelte 5; `npm run build` gera `frontend/dist`.
- [ ] FastAPI monta `StaticFiles(directory="frontend/dist", html=True)` com fallback SPA.
- [ ] `DATABASE_URL` decide SQLite vs Postgres; nenhum SQL cru específico de dialeto.
- [ ] Assets em `ASSETS_DIR` (disco local) atrás de uma interface de storage — S3 depois sem tocar nas rotas.
- [ ] Um worker uvicorn por container; escala horizontal por afinidade de sala.
- [ ] WebSocket com heartbeat e limite de conexões por campanha.
- [ ] Nenhuma dependência de runtime serverless em CI/deploy.

## Referências

- `docs/adr/0001-arquitetura-modular.md` — arquitetura modular (não substituída)
- `docs/pesquisa-vtt-design-visual.md` — paleta e tema "Caverna"
- `docs/pesquisa-vtt-ui-ux.md` — padrões de interação
