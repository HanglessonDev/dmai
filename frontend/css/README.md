# Design System "Caverna" — VTT

Tema dark ultra-contraste, profissional, clean, **flat**, pouco arredondamento, elegante.

## Estrutura

```
frontend/css/
├── design-tokens.css   # variáveis CSS (cores, espaçamento, raios, tipografia)
├── components.css      # componentes base (botão, input, painel, card, badge)
├── vtt-components.css  # componentes específicos da mesa (canvas, token, sidebar, chat, dados)
└── README.md           # este arquivo
```

## Como usar

```html
<link rel="stylesheet" href="css/design-tokens.css">
<link rel="stylesheet" href="css/components.css">
<link rel="stylesheet" href="css/vtt-components.css">
```

## Paleta de cores (Caverna)

| Função | Variável | Cor |
|---|---|---|
| Fundo principal | `--vtt-bg-dark` | `#020617` |
| Superfície (cards/painéis) | `--vtt-bg-surface` | `#0f172a` |
| Superfície elevada | `--vtt-bg-surface-2` | `#1e293b` |
| Hover sutil | `--vtt-bg-hover` | `#334155` |
| Texto principal | `--vtt-text-main` | `#e2e8f0` |
| Texto secundário | `--vtt-text-muted` | `#94a3b8` |
| Destaque primário | `--vtt-accent-primary` | `#22d3ee` (cyan) |
| Ação secundária | `--vtt-accent-secondary` | `#818cf8` (indigo) |
| Perigo / crítico | `--vtt-accent-danger` | `#f87171` (vermelho) |
| Aviso / iniciativa | `--vtt-accent-warning` | `#fbbf24` (âmbar) |
| Sucesso / cura | `--vtt-accent-success` | `#4ade80` (verde) |
| Borda padrão | `--vtt-border` | `#1e293b` |

## Raio (pouco round)

| Variável | Valor | Uso |
|---|---|---|
| `--vtt-radius-sm` | `4px` | botões, inputs, badges |
| `--vtt-radius-md` | `6px` | painéis, cards |
| `--vtt-radius-lg` | `8px` | modais |

## Componentes disponíveis

- `.btn`, `.btn--primary`, `.btn--secondary`, `.btn--danger`, `.btn--ghost`, `.btn--icon`, `.btn--sm`, `.btn--lg`
- `.input`, `.label`
- `.panel`, `.panel--elevated`, `.card`
- `.title`, `.subtitle`
- `.text-main`, `.text-muted`, `.text-dim`, `.text-accent`
- `.badge`, `.badge--primary`, `.badge--danger`, `.badge--warning`, `.badge--success`, `.badge--neutral`
- `.divider`
- Layout da mesa: `.vtt-app`, `.vtt-topbar`, `.vtt-main`, `.vtt-sidebar`, `.vtt-canvas-area`, `.vtt-right-panel`, `.vtt-bottom-bar`
- Mesa: `.vtt-canvas`, `.token`, `.token--selected`, `.token--gm-owner`
- Sidebar: `.vtt-nav`, `.nav-item`, `.nav-item--active`
- Inspector: `.inspector`, `.inspector__section`, `.inspector__title`
- Bottom bar: `.dice-bar`, `.dice-btn`, `.dice-expression`, `.connection-status`
- Chat: `.chat`, `.chat__messages`, `.chat__message`, `.chat__input`
- Iniciativa: `.initiative`, `.initiative__item`, `.initiative__item--active`

## Exemplo visual

Abra `frontend/example.html` no navegador para ver o tema em ação.