<script>
  import { parseSides, rollPlan } from "../dice-animation.js";

  let { roll = null } = $props();

  let dice = $derived(Array.isArray(roll?.dice) ? roll.dice : []);
  let plans = $derived(
    dice.map((die, index) => rollPlan(die.face, parseSides(die.die), index)),
  );
  let shown = $state([]);

  function facesOf(die) {
    const match = String(die ?? "").match(/^d(\d+)$/i);
    return match ? match[1] : "plain";
  }

  function planStyle(plan) {
    return [
      `--die-delay:${plan.delay}ms`,
      `--die-duration:${plan.duration}ms`,
      `--die-spin:${plan.spinDeg}deg`,
      `--die-start:${plan.startDeg}deg`,
      `--die-drift:${plan.driftPx}px`,
    ].join(";");
  }

  $effect(() => {
    const current = plans;
    if (!current.length) {
      shown = [];
      return;
    }
    shown = current.map((plan) => plan.frames[0] ?? plan.face);
    let raf = 0;
    const started = performance.now();
    const tick = (now) => {
      let pending = false;
      shown = current.map((plan) => {
        const elapsed = now - started - plan.delay;
        const frame = Math.floor(elapsed / plan.stepMs);
        if (elapsed >= 0 && frame >= plan.frames.length - 1) return plan.face;
        pending = true;
        if (elapsed < 0) return plan.frames[0] ?? plan.face;
        return plan.frames[frame] ?? plan.face;
      });
      if (pending) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  });
</script>

{#if roll && dice.length}
  <div class="dice-tray" aria-hidden="true">
    {#each dice as die, index (index)}
      <div
        class="die die--d{facesOf(die.die)}"
        class:die--dropped={die.dropped_by != null}
        style={planStyle(plans[index])}
        title={`${die.die}: ${die.face}${die.dropped_by ? ` (descartado por ${die.dropped_by})` : ""}`}
      >
        <span class="die__face">{shown[index] ?? die.face}</span>
      </div>
    {/each}
  </div>
{/if}

<style>
  .dice-tray {
    display: flex;
    flex-wrap: wrap;
    gap: var(--vtt-space-2);
    padding: var(--vtt-space-3);
    background: var(--vtt-bg-surface-2);
    border: 1px solid var(--vtt-border);
    border-radius: var(--vtt-radius-md);
  }

  .die {
    width: 40px;
    height: 40px;
    display: grid;
    place-items: center;
    background: var(--vtt-bg-dark);
    color: var(--vtt-accent-primary);
    font-family: var(--vtt-font-mono);
    font-size: var(--vtt-text-sm);
    font-weight: var(--vtt-font-bold);
    font-variant-numeric: tabular-nums;
    line-height: 1;
    border: 1px solid var(--vtt-border-hover);
    border-radius: var(--vtt-radius-sm);
    will-change: transform;
    animation: dice-roll var(--die-duration, 520ms) cubic-bezier(0.22, 0.72, 0.28, 1) both;
    animation-delay: var(--die-delay, 0ms);
  }

  .die--d4 {
    clip-path: polygon(50% 0, 100% 100%, 0 100%);
    border-radius: 0;
  }

  .die--d4 .die__face {
    transform: translateY(18%);
  }

  .die--d8 {
    clip-path: polygon(50% 0, 100% 50%, 50% 100%, 0 50%);
    border-radius: 0;
  }

  .die--d10 {
    clip-path: polygon(50% 0, 100% 35%, 50% 100%, 0 35%);
    border-radius: 0;
  }

  .die--d12 {
    clip-path: polygon(50% 0, 95% 25%, 95% 75%, 50% 100%, 5% 75%, 5% 25%);
    border-radius: 0;
  }

  .die--d20 {
    clip-path: polygon(50% 0, 93% 25%, 93% 75%, 50% 100%, 7% 75%, 7% 25%);
    border-radius: 0;
    color: var(--vtt-accent-warning);
  }

  .die--d100 {
    border-radius: 50%;
  }

  .die--dropped {
    opacity: 0.35;
    color: var(--vtt-text-muted);
    text-decoration: line-through;
  }

  .die__face {
    line-height: 1;
  }

  /* Animação curta (520ms) é sempre exibida: não depende de configuração do
     navegador/sistema (prefers-reduced-motion ficou de fora de propósito). */

  @keyframes dice-roll {
    0% {
      opacity: 0;
      transform: translate3d(0, -28px, 0) rotate(var(--die-start, -20deg)) scale(0.55);
    }

    20% {
      opacity: 1;
      transform: translate3d(var(--die-drift, 0px), 8px, 0)
        rotate(calc(var(--die-spin, 720deg) * 0.35)) scale(1.08);
    }

    38% {
      transform: translate3d(calc(var(--die-drift, 0px) * -0.35), 10px, 0)
        rotate(calc(var(--die-spin, 720deg) * 0.55)) scale(1.05, 0.94);
    }

    58% {
      transform: translate3d(calc(var(--die-drift, 0px) * 0.45), -11px, 0)
        rotate(calc(var(--die-spin, 720deg) * 0.78)) scale(0.98);
    }

    74% {
      transform: translate3d(0, 5px, 0)
        rotate(calc(var(--die-spin, 720deg) * 0.95)) scale(1.03, 0.96);
    }

    86% {
      transform: translate3d(0, -3px, 0)
        rotate(calc(var(--die-spin, 720deg) * 1.01)) scale(1);
    }

    100% {
      transform: translate3d(0, 0, 0) rotate(var(--die-spin, 720deg)) scale(1);
    }
  }

</style>
