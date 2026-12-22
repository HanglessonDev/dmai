<script>
  let { roll = null } = $props();

  let dice = $derived(Array.isArray(roll?.dice) ? roll.dice : []);

  function facesOf(die) {
    const match = String(die ?? "").match(/^d(\d+)$/i);
    return match ? match[1] : "plain";
  }

  function tilt(index) {
    const sequence = [-28, 18, -12, 32, -20, 8, -35, 24];
    return `${sequence[index % sequence.length]}deg`;
  }
</script>

{#if roll && dice.length}
  <div class="dice-tray" aria-hidden="true">
    {#each dice as die, index}
      <div
        class="die die--d{facesOf(die.die)}"
        class:die--dropped={die.dropped_by != null}
        style={`--die-tilt: ${tilt(index)}; --die-delay: ${index * 35}ms`}
        title={`${die.die}: ${die.face}${die.dropped_by ? ` (descartado por ${die.dropped_by})` : ""}`}
      >
        <span class="die__face">{die.face}</span>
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
    border: 1px solid var(--vtt-border-hover);
    border-radius: var(--vtt-radius-sm);
    animation: dice-land 420ms cubic-bezier(0.2, 0.8, 0.2, 1) both;
    animation-delay: var(--die-delay, 0ms);
  }

  .die--d4 {
    clip-path: polygon(50% 0, 100% 100%, 0 100%);
    border-radius: 0;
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

  @keyframes dice-land {
    0% {
      opacity: 0;
      transform: translateY(-14px) rotate(var(--die-tilt, -20deg)) scale(0.65);
    }
    60% {
      opacity: 1;
      transform: translateY(2px) rotate(0deg) scale(1.06);
    }
    100% {
      opacity: 1;
      transform: translateY(0) rotate(0deg) scale(1);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .die {
      animation: none;
    }
  }
</style>
