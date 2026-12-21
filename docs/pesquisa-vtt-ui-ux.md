# Pesquisa UI/UX de VTTs — Falhas e Acertos dos Concorrentes

**Data:** 2026-12-18 · **Fontes:** GitHub issues/discussions (Foundry, PlanarAlly, Dungeoneer, Above VTT), Reddit (r/VTT, r/FoundryVTT), blogs oficiais, docs, posts top da comunidade.

---

## 1. Resumo executivo

| VTT | Ponto forte de UX | Ponto fraco crítico |
|---|---|---|
| **Foundry VTT** | Extensibilidade infinita (módulos), features profundas | **Curva de aprendizado brutal**, UI densa, mobile quebrado, Electron instável |
| **Roll20** | Onboarding guiado, marketplace integrado, character sheets automáticos | **Lentidão/lag**, Dynamic Lighting histórico difícil, paywall em features core |
| **Owlbear Rodeo** | **Zero-friction**: entra e joga em segundos, sem login, extensões leves | Sem persistence avançada, sem fog of war server-side, limite de features |
| **PlanarAlly** | Self-host/offline, lighting/visão avançados, floors, camadas, mods | UI densa, "client rewrite" contínuo, docs fragmentadas |
| **Above VTT** | DDB import nativo, touch-first, p2p opcional, audio integrado | Código legado (jQuery), manutenção incerta |
| **Dungeoneer** | 5e-focused, SRD integrado, encounter builder | Blank screen no map editor, iOS não suportado, Electron |
| **Atlas VTT** | **Roda no Obsidian** (conhecimento + mesa unificados), open source | Dependente do Obsidian, early stage |
| **Raccoon VTT** | **Mobile-first**, fog/vision/lighting, dice no servidor, desktop local-first | AGPL-3.0 (não serve como base de código), D&D 5.5e específico |

**Padrão claro:** Os VTTs "pesados" (Foundry, Roll20, FGU) sofrem de **feature bloat + debt técnico**; os "leves" (Owlbear, Atlas) ganham por **time-to-first-roll** e simplicidade.

---

## 2. Falhas recorrentes (o que EVITAR)

### 2.1 Curva de aprendizado / onboarding
- **Foundry:** "Primeiros passos" é um wiki de 50+ páginas. Usuários novos param no *setup* de mundo/sistema. Issue #9253 (deleted) era um épico "UX Streamlining and Improvement Focus" — a própria equipe admite o problema.
- **Fantasy Grounds:** UI estilo Windows 95, terminologia própria ("campaign", "module", "extension" confusos).
- **Roll20:** Onboarding melhor, mas **character sheet selection** confunde (qual escolher? 2024 vs 2014 vs custom).
- **Lição:** **Onboarding guiado por objetivo** ("quero mestrar 5e agora" → 3 cliques e está rodando) > documentação enciclopédica.

### 2.2 Mobile / touch / Electron
- **Foundry Electron:** Grey screen ao acordar do sleep (#8596, 1.5 anos pra fixar). Touch: "Implement a UI for moving a controlled token in a mobile context" (#8596 related) — ainda aberto.
- **Dungeoneer:** "Support iOS devices" (#109 aberto desde maio/2025), "Blank Screen on the Map Editor" (#99).
- **Above VTT:** Touch/dice context menus fixados recentemente (commits dez/2026).
- **Lição:** **Mobile-first não é opcional**. Canvas + touch + gesture (pinch/zoom, drag, long-press) desde o dia 1. Electron só se wrapper nativo com GPU context recovery.

### 2.3 Performance percebida
- **Roll20:** "Slow/laggy" é a #1 reclamação no Reddit. Dynamic Lighting beta (dez/2026) promete "faster setup, editable barriers" — admitindo que o anterior era lento.
- **Foundry:** Canvas rendering pesado; modules não auditados degradam FPS.
- **PlanarAlly:** "Big client rewrite" (2021) e "Dashboard redesign" (2021) — rewrites contínuos sinalizam debt.
- **Lição:** **Orçamento de frame** (60fps no canvas) > features. Virtualização de layers, culling, web workers para lighting/fog.

### 2.4 Editor de texto / rich content
- **Foundry:** Source code editor não salva se tinha `<hr>`, `<br>`, `<img>` inicialmente (#8142). Rich text editor "parece fine" mas o source mode quebra.
- **Roll20:** Content Sharing redesign (dez/2026) — "formerly called Compendium Sharing" — nomenclatura confusa.
- **Lição:** **Um editor, dois modos** (visual/source) com round-trip garantido. Tipagem forte no conteúdo (TipTap/ProseMirror + schema).

### 2.5 Fog of War / Vision / Lighting UX
- **Foundry:** "Fill Transparency and Hover-to-Reveal States for Regions on Token Layer" (#8115 deleted) — usuários pedem *hover preview* de fog/light.
- **PlanarAlly:** Blog "Changes to the vision & access systems — Removing 'is a Token' and more" (fev/2025) — modelo mental confuso ("is a Token" vs "has vision").
- **CozyVTT:** Docs mostram "Fog allows you to hide parts of your scene from your players" — simples, declarativo.
- **Lição:** **Modelo mental único**: "Fog = ocultar, Light = revelar, Vision = interseção". Hover preview obrigatório antes de confirmar.

### 2.6 Nomenclatura e IA (Information Architecture)
- **Foundry:** "World" vs "System" vs "Module" vs "Compendium Pack" — usuários confundem.
- **Roll20:** "Compendium Sharing" → "Content Sharing" (rename confuso).
- **PlanarAlly:** "Locations" + "Floors" + "Layers" + "Scenes" — 4 conceitos espaciais.
- **Lição:** **Máximo 3 conceitos core** (ex.: Campaign → Scene → Layer). Nomes que usuários *já conhecem* (mapa, camada, token).

### 2.7 Persistence & Recovery
- **Foundry:** Save migration (`save.py` no PA) — versionamento de save é crítico.
- **Roll20:** Cloud-only, sem export local confiável.
- **Owlbear:** Sala = link, sem persistence nativa (extensions salvam).
- **Lição:** **Auto-save + export/import JSON** desde v0.1. Versionamento de schema no save.

---

## 3. Acertos (o que COPIAR)

### 3.1 Time-to-first-roll (Owlbear Rodeo)
- **Entrar → Criar sala → Compartilhar link → Jogar** em < 30s. Sem conta, sem install, sem config.
- **Extensões** como "apps" leves (dice, cards, initiative) — instala com 1 clique.
- **Copy para seu app:** Modo "quick start" (campanha temporária, 1 clique) + link de convite que *funciona*.

### 3.2 Self-host + Offline-first (PlanarAlly)
- "Run your own server with full control over your data. Works offline once set up."
- Asset store local, sem dependência de CDN externo.
- **Copy:** Self-host como *default*, não afterthought. Tailscale/LAN = multiplayer zero-config.

### 3.3 Knowledge + Table unificado (Atlas VTT)
- Roda **dentro do Obsidian**: notas da campanha, mapas, tokens, fog — tudo no mesmo vault.
- 153 upvotes, 63 comentários no r/VTT — validação forte do conceito.
- **Copy:** Integração nativa com ferramenta de notas do usuário (Obsidian, Notion, Logseq, VS Code). MCP server para isso.

### 3.4 Dynamic Lighting "editable barriers" (Roll20 Beta dez/2026)
- Barreiras editáveis (não re-desenhar), snapping de portais, hotbar centralizada, token controls.
- **Copy:** **Direct manipulation** (arrastar pontos da barreira) > modal de configuração. Snapping visual.

### 3.5 DDB Import nativo (Above VTT / Foundry ddb-importer)
- Importar personagem/monstro do D&D Beyond → token + sheet preenchido.
- **Copy:** Pipeline de import: URL/API → schema interno → token + sheet + avatar. Open5e/SRD fallback.

### 3.6 Mods/Extensions como "apps" (Foundry / Owlbear / PlanarAlly)
- **Foundry:** 3 camadas (core / system / module) — ecossistema massivo.
- **Owlbear:** Extensions leves, instalam na sala, não no core.
- **PlanarAlly:** `mod.toml` + `modApi` versionado + dependency ranges.
- **Copy:** Seu **ADR 0001** já define isso: módulos internos primeiro, pacotes de conteúdo (fase 2), mods externos (fase 3). `enabled` flag + `provides`/`depends_on`.

### 3.7 Server-authoritative + WebSocket (CozyVTT / st_vtt / Foundry)
- CozyVTT: "server-authoritative dice, chat/whispers, tokens, maps, initiative, character sheets" via MCP.
- st_vtt: `Hub` com outbox por cliente, drop de lento (código 1013), `ref`/`ack`.
- **Copy:** **Server-authoritative** para tudo que afeta estado compartilhado (tokens, fog, initiative, dice). Cliente = view + input.

### 3.8 Documentação por papel (PlanarAlly)
- Docs separam: Player → DM → Server Owner. "Learn section walks through a first session step by step."
- **Copy:** Docs/tutorial *por jornada*, não por feature.

### 3.9 Mobile-first + desktop local-first (Raccoon VTT)
- **Feito para celular primeiro**: tablet, laptop e TV também, tudo em live sync. Cada dispositivo recebe apenas o que o DM revelou.
- **Desktop app** roda servidor + Postgres próprio no PC do mestre; jogadores da mesma rede entram via QR code / link. Zero-config LAN.
- **Fog of war + visão**: party vision com walls, doors, lights, darkvision, raised ground, weather.
- **Tokens**: HP, conditions, elevation, lights, ride/carry/drag, movement tracking, traps, áreas de efeito com altura.
- **Dice no servidor**: todos veem o mesmo resultado; ainda pode rolar dado físico e digitar o total.
- **Mapas de várias fontes**: imagem, blank grid, starter maps, map builder, dungeon gerado, Universal VTT (Dungeondraft, Arkenforge...).
- **Copy para seu app:** (a) **canvas touch-first desde o dia 1** (pinch/zoom, drag, long-press); (b) **desktop local-first como default** (servidor roda no PC do mestre, túnel/cloudflare para expor); (c) **fog/vision com modelo mental simples**: "Fog = ocultar, Light = revelar, Vision = interseção"; (d) **server-authoritative dice** (todos veem o mesmo resultado).
- **Nota de licença:** Raccoon VTT é **AGPL-3.0** e stack **Node/Fastify/React/Konva/Postgres** — serve como **referência de produto/features apenas**, não como base de código. O dmai continua FastAPI + Python (ADR 0001/0002).

---

## 4. Diretrizes de design para seu VTT

### 4.1 Princípios norteadores

| Princípio | Regra prática |
|---|---|
| **Zero-friction start** | "Quero mestrar agora" → 3 cliques, sala rodando, link copiável |
| **Mobile-first canvas** | Pinch/zoom, drag, long-press, touch-dice funcionando no dia 1 |
| **Server-authoritative** | Cliente envia *intenção*, servidor valida + broadcast |
| **Direct manipulation** | Arrastar token = move; arrastar ponto de parede = edita; hover = preview |
| **Progressive disclosure** | Básico (mapa + token + dice) visível; avançado (fog, lighting, initiative) em painéis colapsáveis |
| **Self-host default** | Docker compose up; Tailscale/LAN; sem cloud obrigatória |
| **Extensível por design** | Registry de módulos (ADR 0001) + `pydantic → TS` types generation |
| **AI-ready** | MCP server expõe ações da mesa (dmai como módulo `ai_gm`) |

### 4.2 Arquitetura de tela (layout)

```
┌─────────────────────────────────────────────────────────────┐
│  Top Bar: Campaign name | Scene tabs | Connection status    │
├───────────────┬───────────────────────────────┬─────────────┤
│  Left Panel   │      CANVAS (mapa)            │ Right Panel │
│  (collapsível)│  - Layers: BG, Grid, Tokens,  │ (collapsível)│
│  - Scenes     │    Fog, Lights, Drawings      │  - Inspector │
│  - Layers     │  - Pan/Zoom (mouse/touch)     │    (token/   │
│  - Assets     │  - Fog preview on hover       │    shape)    │
│  - Actors     │                               │  - Chat      │
│  - Journal    │                               │  - Initiative│
│  - Compendium │                               │  - Dice      │
└───────────────┴───────────────────────────────┴─────────────┘
│  Bottom Bar: Dice roller | Chat input | Turn tracker | Mic   │
└─────────────────────────────────────────────────────────────┘
```

- **Painéis colapsáveis** (persistidos no localStorage) — usuário decide densidade.
- **Scene tabs** no topo (como browser) — troca rápida entre mapas.
- **Inspector contextual** — clica no token → painel direito mostra props editáveis.

### 4.3 Interações core (mapeamento)

| Ação | Desktop | Mobile/Touch | Server event |
|---|---|---|---|
| Mover token | Drag | Drag (1 dedo) | `token.move` (x,y) |
| Rotacionar token | Scroll wheel / R + drag | Two-finger rotate | `token.rotate` (deg) |
| Medir distância | Ruler tool (click-drag) | Two-finger drag (ruler appears) | `ruler.measure` |
| Fog reveal | GM: paint tool | GM: paint tool (touch) | `fog.reveal` (polygon) |
| Light config | Click light → inspector | Long-press light → inspector | `light.update` |
| Rolar dados | Click dice bar / hotkey | Tap dice bar / shake | `dice.roll` (expr) |
| Iniciativa | Click tracker | Tap tracker | `initiative.add` |

### 4.4 Estados de loading / feedback

- **Optimistic UI:** Drag token → move local instant → server ack → correção se colisão.
- **Skeleton screens** para assets carregando (mapas grandes).
- **Toast não-intrusivo** para "Saved", "Synced", "Reconnected".
- **Connection badge** (verde/amarelo/vermelho) sempre visível.

### 4.5 Accessibility (a11y) — mínimo viável

- Navegação por Tab completa (canvas incluído via roving tabindex).
- Screen reader: anuncia "Token Goblin movido para (12, 8)".
- Contraste WCAG AA (tema dark/light/paper como st_vtt).
- Reduce motion: desabilita animações de pan/zoom/dice.

---

## 5. Roadmap de UX (fases)

| Fase | Entregável UX | Critério de aceite |
|---|---|---|
| **0 (spike)** | Canvas + token drag + pan/zoom + WebSocket + dice server-side | 2 players movem tokens, rolam dados, veem um ao outro em < 5s |
| **1 (MVP)** | Quick-start (1 clique), scenes tabs, layers básicas, fog paint, light point, initiative tracker, chat, dice bar, invite link | Grupo roda uma sessão 5e completa sem travar |
| **2** | Character sheet (5e SRD), DDB import, compendium search, asset upload, grid/snap, ruler, measurements | "Mestre prepara mapa + monstros em 10 min" |
| **3** | Dynamic lighting (shadowcasting), fog of war (explored memory), walls/doors, audio ambience, macros | Paridade feature-core com Foundry/Above para 5e |
| **4** | Módulos internos (ADR 0001): `ai_gm` (dmai), `obsidian-sync` (Atlas-style), `video-call` (Jitsi/WebRTC) | Diferencial competitivo: IA no loop + knowledge base unificada |
| **5** | Marketplace de pacotes de conteúdo (JSON + checksum), mods externos (zip + modApi) | Ecossistema sustentável |

---

## 6. Checklist de "não repita estes erros"

- [ ] **Não** exija conta/login para testar (modo guest/temp campaign).
- [ ] **Não** use Electron sem GPU context recovery testado.
- [ ] **Não** faça rich text editor proprietário (use TipTap/ProseMirror).
- [ ] **Não** crie > 3 conceitos espaciais core (Scene/Layer/Zone).
- [ ] **Não** salve só na nuvem (export/import JSON local obrigatório).
- [ ] **Não** deixe mobile/touch para "depois" (canvas é touch-first).
- [ ] **Não** force módulos no core (registry + `enabled` flag desde v0.1).
- [ ] **Não** ignore a11y (contraste, teclado, screen reader mínimo).
- [ ] **Não** faça Dynamic Lighting "re-desenhar parede" (direct manipulation).
- [ ] **Não** renomeie conceitos estabelecidos (World/System/Module → Campaign/Scene/Layer).

---

## 7. Referências (para voltar no código)

- **st_vtt** (`F:\GitHub\Python\vtt-study\st_vtt`): `ws.py` (Hub/outbox), `service.py` (server-authoritative Render), `patch.py` (diff-match-patch), `dice.py`/`rolls.py`.
- **PlanarAlly** (`F:\GitHub\Python\vtt-study\PlanarAlly`): `server/src/api/socket/shape/` (token handling), `generate_types.sh` (pydantic→TS), blog posts (vision rewrite, client rewrite, dashboard redesign).
- **CozyVTT** (`F:\GitHub\Python\vtt-study\CozyVTT`): `backend/docs/WEBSOCKET_DOCUMENTATION.md` (event inventory), `backend/prisma/schema.prisma` (data model), MCP bridge.
- **Above VTT** (`F:\GitHub\Python\vtt-study\AboveVTT`): Touch/dice context menu fixes, DDB import, p2p.
- **Dungeoneer** (`F:\GitHub\Python\vtt-study\Dungeoneer`): iOS gap, map editor blank screen, encounter builder.
- **Owlbear Rodeo Docs**: Rooms/Scenes/Images/Fog/Drawing/Text — IA simples e declarativa.
- **r/VTT top posts**: Atlas VTT (Obsidian integration), Adunata (2D+3D), BirdieMaps (map maker).
- **Raccoon VTT** (`https://github.com/jwhitlow45/raccoon-vtt`): mobile-first, desktop local-first (QR code LAN), fog/vision/lighting, server-authoritative dice, Universal VTT map import, AGPL-3.0 — **referência de produto/features, não de código**.

---

## 8. Próximo passo sugerido

1. **Spike UX (1-2 semanas):** Canvas Pixi.js + token drag + pan/zoom + WebSocket (st_vtt Hub pattern) + dice server-side. Teste com 2 janelas (GM + player) em mobile real.
2. **Design system:** Tokens de cor/spacing/tipografia (Theme) + componentes base (Button, Panel, Tab, Inspector, DiceBar, Chat) — base para todos os módulos.
3. **Quick-start flow:** `POST /api/campaigns/quick` → retorna `{ join_url, gm_token }` → abre em aba nova.

Quando quiser, começo o spike ou o design system.