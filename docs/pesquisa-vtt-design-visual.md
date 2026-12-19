# Pesquisa de Design Visual — Cores, Tema e UI de VTTs

**Data:** 2026-12-18 · **Método:** extração de variáveis CSS e paletas hex dos sites oficiais dos concorrentes (PlanarAlly, Foundry VTT, Roll20, Owlbear Rodeo).

---

## 1. Paletas dos concorrentes (cores reais extraídas do CSS)

### PlanarAlly — `planarally.io`
| Função | Cor | Uso |
|---|---|---|
| Background escuro | `#091a28` | Header, fundo principal (dark mode) |
| Background claro | `#ffffff` / `#fffffff2` | Fundo claro, cards |
| Texto escuro | `#222` / `#333` | Texto em fundo claro |
| Texto claro | `#eee` | Texto em fundo escuro |
| Cinza médio | `#b4b4b4` | Texto secundário, bordas |
| Verde de sucesso | `#00835c` | Botões primários, ações positivas |
| Bege/papel | `#f1e7d0e1` | Overlay de papel/pergaminho |
| Cinza claro | `#e2ecec` | Fundos secundários |

**Estilo:** Dark mode por padrão, tom azul-escuros, verde de destaque. Interface densa, muitos painéis.

### Foundry VTT — `foundryvtt.com` (CSS do site)
O site usa um sistema de cores nomeado por temperatura e claridade:

| Variável | Cor | Significado |
|---|---|---|
| `--color-cool-5` | `#0b0a13` | Fundo escuro principal (quase preto-azulado) |
| `--color-dark-1` | `#111` | Superfícies escuras |
| `--color-dark-2` | `#222` | Superfícies médias |
| `--color-dark-3` | `#333` | Superfícies claras escuras |
| `--color-light-1` | `#f7f3e8` | Papel/pergaminho claro |
| `--color-light-2` | `#efe6d8` | Papel médio |
| `--color-light-3` | `#e7d1b1` | Papel escuro |
| `--color-warm-1` | `#ee9b3a` | Laranja (destaque quente) |
| `--color-warm-2` | `#c9593f` | Vermelho-alaranjado |
| `--color-warm-3` | `#5d142b` | Vinho escuro |
| `--color-cool-3` | `#584a75` | Roxo cinza |
| `--color-cool-4` | `#302831` | Roxo escuro |

**Estilo:** Dark mode sofisticado, inspiração em mesa de madeira e papel envelhecido. Cores nomeadas por temperatura (warm/cool/light/dark) — ótimo modelo para nomes de variáveis.

### Roll20 — `roll20.net` (CSS de cores)
| Variável | Cor | Uso |
|---|---|---|
| `--color-primary-base` | `#E1008c` | Magenta primária (marca) |
| `--color-secondary-base` | `#702C91` | Roxo secundário |
| `--color-proficiency-base` | `#0B7BB8` | Azul (perícia) |
| `--color-hp-base` | `#00853C` | Verde (vida/saúde) |
| `--color-critical-base` | `#DA1C17` | Vermelho (crítico/dano) |
| `--color-warning-base` | `#FFAB00` | Laranja (aviso) |
| `--color-text` | `#1E1523` | Texto principal |
| `--color-text-secondary` | `#625B65` | Texto secundário |
| `--color-surface1` | `#ffffff` | Superfície principal |
| `--color-surface2` | `#f5f5f5` | Superfície secundária |
| `--color-card` | `#FEF2F9` | Cards (rosa clarinho) |

**Estilo:** Light mode por padrão no site, magenta forte como cor de marca, cores semânticas por função (hp, critical, warning, proficiency).

### Owlbear Rodeo — `owlbear.rodeo`
Não foi possível extrair CSS (SPA carrega styles via JS), mas visualmente é **minimalista, clean, tons neutros**, interface reduzida ao mínimo.

---

## 2. Análise comparativa de direção visual

| Dimensão | PlanarAlly | Foundry | Roll20 | Owlbear |
|---|---|---|---|---|
| **Modo padrão** | Dark | Dark | Light | Neutro |
| **Cor de marca** | Verde `#00835c` | Magenta/Laranja quente | Magenta `#E1008c` | Nenhuma forte |
| **Fundo da mesa** | Azul escuro | Preto-azulado `#0b0a13` | Branco/cinza | Limpo/branco |
| **Textura** | Plana | Papel envelhecido | Plana/plástica | Plana |
| **Densidade de UI** | Alta (muitos painéis) | Alta | Média | Baixa |
| **Tipografia** | Sans-serif | Serif + Sans (fantasy) | Sans-serif | Sans-serif |
| **Mobile** | Ruim | Ruim | Médio | Bom |

**Padrão de falha:** VTTs "pesados" (Foundry, PlanarAlly) usam dark mode denso com muitas cores — pode cansar em sessões longas. VTTs "leves" (Owlbear) priorizam limpeza mas perdem informação. Roll20 usa light mode no site mas a mesa é escura.

---

## 3. Proposta de tema para o seu VTT (FastAPI/Python)

Recomendo **três variantes de tema**, selecionável pelo usuário (cliente guarda preferência no localStorage):

### Variante A — "Taverna" (padrão, dark aconchegante)
Inspirada em Foundry + PlanarAlly, mas mais suave.

| Token | Cor | Uso |
|---|---|---|
| `--bg-dark` | `#0f172a` (slate-900) | Fundo principal, janela principal |
| `--bg-surface` | `#1e293b` (slate-800) | Cards, painéis, modais |
| `--bg-surface-hover` | `#334155` (slate-700) | Hover de itens selecionáveis |
| `--bg-paper` | `#f3f0e8` | Pergaminho, fichas, anotações |
| `--text-main` | `#f8fafc` (slate-50) | Texto principal em dark |
| `--text-muted` | `#94a3b8` (slate-400) | Texto secundário |
| `--accent-primary` | `#0f766e` (teal-700) | Botões primários, ações |
| `--accent-secondary` | `#7c3aed` (violet-600) | Ações secundárias, magia |
| `--accent-danger` | `#dc2626` (red-600) | Dano, crítico, remover |
| `--accent-warning` | `#d97706` (amber-600) | Aviso, iniciativa ativa |
| `--accent-success` | `#16a34a` (green-600) | Vida, cura, sucesso |
| `--border` | `#334155` (slate-700) | Bordas sutis |
| `--shadow` | `rgba(0,0,0,0.4)` | Sombras de elevação |

### Variante B — "Estudo" (light, papel e tinta)
Para quem joga de dia ou prefere clareza máxima.

| Token | Cor | Uso |
|---|---|---|
| `--bg-dark` | `#ffffff` | Fundo principal |
| `--bg-surface` | `#f8fafc` | Cards, painéis |
| `--bg-paper` | `#fdfbf7` | Pergaminho quente |
| `--text-main` | `#1e293b` | Texto principal |
| `--text-muted` | `#64748b` | Texto secundário |
| `--accent-primary` | `#0f766e` | Botões primários |
| `--accent-secondary` | `#6b21a8` | Magia/secundário |
| `--accent-danger` | `#b91c1c` | Dano/crítico |
| `--accent-warning` | `#b45309` | Aviso |
| `--accent-success` | `#15803d` | Vida/cura |

### Variante C — "Caverna" (dark ultra-contraste, foco total na mesa)
Para sessões noturnas, menor distraçāo.

| Token | Cor | Uso |
|---|---|---|
| `--bg-dark` | `#020617` (slate-950) | Fundo quase preto |
| `--bg-surface` | `#0f172a` | Painéis |
| `--bg-paper` | `#1c1917` | Fichas (preto quente) |
| `--text-main` | `#e2e8f0` | Texto principal |
| `--accent-primary` | `#22d3ee` (cyan-400) | Destaque brilhante |
| `--accent-danger` | `#f87171` | Dano |
| `--accent-warning` | `#fbbf24` | Aviso |

---

## 4. Tipografia recomendada

| Elemento | Fonte | Motivo |
|---|---|---|
| **UI (botões, menus, labels)** | `Inter` ou `system-ui` (sans-serif) | Legibilidade em tamanhos pequenos, moderno |
| **Títulos e headlines** | `Cinzel` ou `Playfair Display` (serif) | Toque fantasy/medieval sem exagero |
| **Texto de ficha/anotação** | `Lora` ou `Merriweather` (serif) | Leitura longa em papel/pergaminho |
| **Mono (dados, macros, código)** | `Fira Code` ou `JetBrains Mono` | Dados técnicos, rolagens |
| **Título do app (logo)** | Fonte personalizada ou `Cinzel` decorativo | Identidade visual |

**Regra:** no máximo 2 famílias diferentes na UI. Serif só para títulos e texto longo; sans para tudo o que é interativo.

---

## 5. Componentes de UI do VTT (design de cada tela)

### 5.1 Layout geral (tela da mesa)

```
┌─────────────────────────────────────────────────────────────┐
│  Top Bar: [Menu] Campanha | Scenes ▼ | User ⚙ | 🔊 Mic     │
├─────────────┬───────────────────────────────┬───────────────┤
│  Left       │          CANVAS               │ Right Panel   │
│  (colapsível│  Layers: BG ▾ Grid Tokens     │ (inspector)   │
│   painel)   │  Fog ▾ Lights ▾ Drawings ▾    │               │
│  - Scenes   │                               │  - Inspector  │
│  - Layers   │  [Pan] [Zoom] [Ruler] [Draw]  │    (ativo)    │
│  - Assets   │                               │  - Chat       │
│  - Actors   │                               │  - Initiative │
│  - Journal  │                               │  - Dice Bar   │
└─────────────┴───────────────────────────────┴───────────────┘
│  Bottom Bar: [Dice] [Chat] [Turn Tracker] [Connection]      │
└─────────────────────────────────────────────────────────────┘
```

**Regras de layout:**
- Painéis laterais colapsáveis (persistir estado no localStorage).
- Scene tabs se houver mais de uma cena (como abas de navegador).
- Inspector **contextual**: clicou no token → painel direito mostra props editáveis desse token.
- Bottom bar sempre visível (dados, chat, turno).

### 5.2 Componentes específicos

| Componente | Comportamento visual | Referência |
|---|---|---|
| **Token no canvas** | Borda de seleção (2px, cor do dono), halo de luz opcional, tooltip de hover com nome + HP | Foundry token borders |
| **Iniciativa** | Lista horizontal na bottom bar, turno atual destacado com anel pulsante, ordem numerada | Above VTT / Foundry |
| **Chat** | Bolhas à esquerda (jogador) / direita (GM), whispers em fundo diferente, rolagem de dados embutida | Roll20 chat |
| **Dice Bar** | Botões de dados (d4, d6, d8, d10, d12, d20, d100) + campo de expressão livre (`2d6+3`) | PlanarAlly / Above |
| **Fog of War** | GM pinta com pincel; jogadores veem apenas área explorada (máscara semitransparente); hover mostra "reveal preview" | Foundry #8115 (pedido de hover preview) |
| **Dynamic Lighting** | Fontes de luz com raio configurável, paredes bloqueiam visão, toggle "linha de visão" | Roll20 editable barriers |
| **Character Sheet** | Abas (Atributos, Perícias, Equipamento), edição inline, salvar com Ctrl+S | Foundry sheets |

---

## 6. Dark mode vs Light mode vs Paper mode

Decisão de design: **o app suporta os três**, mas o default é **Dark (Taverna)** por ser o padrão dos VTTs modernos e causar menos fadiga em sessões noturnas.

- **Detecção automática:** respeitar `prefers-color-scheme` do SO na primeira visita.
- **Alternância:** botão de tema no top bar (ícone de sol/lua/papel).
- **Persistência:** escolha salva em localStorage e sincronizada com o servidor (preferência de usuário).
- **Fichas de personagem:** sempre em "paper mode" (fundo bege claro) independente do tema da mesa, para facilitar leitura.

---

## 7. Checklist de acessibilidade (a11y)

- [ ] Contraste mínimo WCAG AA (4.5:1 texto normal, 3:1 texto grande) em todos os 3 temas.
- [ ] Navegação completa por teclado (Tab) incluindo o canvas (usar roving tabindex para tokens selecionáveis).
- [ ] Screen reader anuncia: "Token Goblin movido para (12, 8)", "Sua vez na iniciativa", "Dado d20 rolado: 17".
- [ ] `prefers-reduced-motion`: desabilitar animações de pan/zoom/dados rolando.
- [ ] Indicador de conexão (verde/amarelo/vermelho) sempre visível + texto alternativo.
- [ ] Foco visível em todos os elementos interativos (anel de foco 2px, cor de acento).

---

## 8. Fontes e ativos recomendados (gratuitos/open)

| Ativo | Fonte | Licença |
|---|---|---|
| Fonte UI | Inter (Google Fonts) | SIL OFL |
| Fonte títulos | Cinzel (Google Fonts) | SIL OFL |
| Fonte mono | Fira Code (Google Fonts) | SIL OFL |
| Ícones | Lucide ou Heroicons | ISC / MIT |
| Tokens de dado | SVG próprios ou game-icons.net | CC BY |
| Mapas de teste | Azgaar's Fantasy Map Generator | MIT |

---

## 9. Referências visuais para copiar

- **Foundry:** sistema de nomeação de cores (`--color-warm-1`, `--color-light-1`, etc.) — adotar convenção similar no seu CSS.
- **Roll20:** cores semânticas por função de jogo (`hp-base`, `critical-base`, `warning-base`) — adotar para dados e status.
- **PlanarAlly:** verde de ação positiva (`#00835c`) e fundo azul-escuro (`#091a28`) — base para a Variante A.
- **Owlbear:** interface reduzida, zero-friction — inspiração para o modo "quick start".
- **st_vtt:** temas light/dark/paper em fichas (`paper` theme sets serif, ink hairlines, no colour) — copia direta para ficha do personagem.

---

## 10. Próximo passo: design system

Quando você decidir a variante padrão (recomendo **A — Taverna**), crio:
1. `tailwind.config.js` ou arquivo CSS com as variáveis de cor (tokens).
2. Componentes base: `Button`, `Panel`, `Tab`, `Inspector`, `DiceBar`, `ChatBubble`, `Token` (canvas).
3. Tema alternável via classe no `<html>` (ex: `data-theme="taverna"`).

Qual variante você quer como padrão? Ou prefere definir as cores exatas antes?