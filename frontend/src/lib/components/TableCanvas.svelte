<script>
  import { Maximize, Grid } from "lucide-svelte";

  let { tokens = [], selectedId = $bindable(null) } = $props();

  const GRID = 64;
  const MIN_SCALE = 0.25;
  const MAX_SCALE = 3;

  /** @type {HTMLElement | null} */
  let stage = $state(null);

  let view = $state({ x: 0, y: 0, scale: 1 });

  /** @type {{type: 'pan', sx: number, sy: number, vx: number, vy: number}
   *       | {type: 'drag', token: any, sx: number, sy: number, tx: number, ty: number}
   *       | null} */
  let gesture = null;

  const clamp = (value, lo, hi) => Math.min(hi, Math.max(lo, value));

  const gridStyle = $derived(
    `background-size:${GRID * view.scale}px ${GRID * view.scale}px;` +
      `background-position:${view.x}px ${view.y}px;`
  );

  const worldStyle = $derived(
    `transform: translate(${view.x}px, ${view.y}px) scale(${view.scale});`
  );

  function startPan(event) {
    if (event.button !== 0 && event.button !== 1) return;
    gesture = { type: "pan", sx: event.clientX, sy: event.clientY, vx: view.x, vy: view.y };
    attach();
  }

  function startDrag(event, token) {
    if (event.button !== 0) return;
    event.stopPropagation();
    selectedId = token.id;
    gesture = { type: "drag", token, sx: event.clientX, sy: event.clientY, tx: token.x, ty: token.y };
    attach();
  }

  function attach() {
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", endGesture);
    window.addEventListener("pointercancel", endGesture);
  }

  function detach() {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", endGesture);
    window.removeEventListener("pointercancel", endGesture);
  }

  function onMove(event) {
    if (!gesture) return;
    const dx = event.clientX - gesture.sx;
    const dy = event.clientY - gesture.sy;

    if (gesture.type === "pan") {
      view.x = gesture.vx + dx;
      view.y = gesture.vy + dy;
    } else {
      gesture.token.x = Math.round(gesture.tx + dx / view.scale);
      gesture.token.y = Math.round(gesture.ty + dy / view.scale);
    }
  }

  function endGesture() {
    gesture = null;
    detach();
  }

  function onWheel(event) {
    event.preventDefault();
    if (!stage) return;

    const rect = stage.getBoundingClientRect();
    const px = event.clientX - rect.left;
    const py = event.clientY - rect.top;

    // mundo sob o cursor (invariante ao zoom)
    const worldX = (px - view.x) / view.scale;
    const worldY = (py - view.y) / view.scale;

    const factor = event.deltaY < 0 ? 1.1 : 1 / 1.1;
    const scale = clamp(view.scale * factor, MIN_SCALE, MAX_SCALE);

    view.x = px - worldX * scale;
    view.y = py - worldY * scale;
    view.scale = scale;
  }

  function resetView() {
    view = { x: 0, y: 0, scale: 1 };
  }
</script>

<main
  class="vtt-canvas-area"
  bind:this={stage}
  onpointerdown={startPan}
  onwheel={onWheel}
  role="application"
  aria-label="Mesa da campanha"
>
  <div class="stage-grid" style={gridStyle}></div>

  <div class="world" style={worldStyle}>
    {#each tokens as token (token.id)}
      <div
        class="token"
        class:token--selected={selectedId === token.id}
        class:token--gm-owner={token.kind === "enemy"}
        style="left:{token.x}px; top:{token.y}px;"
        role="button"
        tabindex="0"
        aria-label={token.name}
        onpointerdown={(event) => startDrag(event, token)}
        onkeydown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            selectedId = token.id;
          }
        }}
      >
        <span class="token__label">{token.name.slice(0, 2).toUpperCase()}</span>
        <span class="token__hp">
          <span
            class="token__hp-fill"
            style="width:{Math.max(0, Math.min(100, (token.hp / token.maxHp) * 100))}%"
          ></span>
        </span>
      </div>
    {/each}
  </div>

  <div class="canvas-toolbar">
    <button class="btn btn--ghost btn--sm" onclick={resetView} title="Centralizar" aria-label="Centralizar visão">
      <Maximize size={20} strokeWidth={2} />
    </button>
    <span class="canvas-zoom">{Math.round(view.scale * 100)}%</span>
  </div>
</main>

<style>
  .stage-grid {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background-image:
      linear-gradient(to right, var(--vtt-border) 1px, transparent 1px),
      linear-gradient(to bottom, var(--vtt-border) 1px, transparent 1px);
    opacity: 0.55;
  }

  .world {
    position: absolute;
    inset: 0;
    transform-origin: 0 0;
    pointer-events: none;
  }

  .world .token {
    pointer-events: auto;
    width: 48px;
    height: 48px;
    flex-direction: column;
    gap: 3px;
    user-select: none;
  }

  .token__hp {
    position: absolute;
    left: 3px;
    right: 3px;
    bottom: 2px;
    height: 3px;
    background: rgba(0, 0, 0, 0.55);
    border-radius: 1px;
    overflow: hidden;
  }

  .token__hp-fill {
    display: block;
    height: 100%;
    background: var(--vtt-accent-success);
  }

  .canvas-toolbar {
    position: absolute;
    right: var(--vtt-space-3);
    bottom: var(--vtt-space-3);
    display: flex;
    align-items: center;
    gap: var(--vtt-space-2);
    padding: var(--vtt-space-1) var(--vtt-space-2);
    background: var(--vtt-bg-surface);
    border: 1px solid var(--vtt-border);
    border-radius: var(--vtt-radius-sm);
    z-index: var(--vtt-z-panel);
  }

  .canvas-zoom {
    font-family: var(--vtt-font-mono);
    font-size: var(--vtt-text-xs);
    color: var(--vtt-text-muted);
    min-width: 3ch;
    text-align: right;
  }
</style>
