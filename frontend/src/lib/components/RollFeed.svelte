<script>
  import { rolls } from "../stores/rolls.svelte.js";
  import {
    diceBreakdown,
    formatTime,
    primaryValue,
    summary,
  } from "../dice-format.js";
  import DiceTray2D from "./DiceTray2D.svelte";
  import { Lock, ScrollText } from "lucide-svelte";
</script>

<div class="roll-feed">
  {#key rolls.latest?.id}
    <DiceTray2D roll={rolls.latest} />
  {/key}

  {#if !rolls.items.length}
    <div class="roll-feed__empty">
      <ScrollText size={20} strokeWidth={2} />
      <p>Nenhuma rolagem ainda. Use a barra de dados abaixo.</p>
    </div>
  {:else}
    <div class="roll-feed__list">
      {#each rolls.items as roll (roll.id)}
        <article
          class="roll-card"
          class:roll-card--private={roll.visibility === "gm_only"}
          title={summary(roll)}
        >
          <header class="roll-card__meta">
            <span class="roll-card__who">
              <span class="roll-card__author">{roll.author}</span>
              {#if roll.visibility === "gm_only"}
                <span class="roll-card__private">
                  <Lock size={12} strokeWidth={2} /> Só para o mestre
                </span>
              {/if}
            </span>
            <time class="roll-card__time" datetime={roll.created_at}>
              {formatTime(roll.created_at)}
            </time>
          </header>

          <div class="roll-card__headline">
            <span class="roll-card__formula">{roll.formula}</span>
            <span class="roll-card__total">{primaryValue(roll)}</span>
          </div>

          {#if roll.outcomes && Object.keys(roll.outcomes).length}
            <div class="roll-card__outcomes">
              {#each Object.entries(roll.outcomes) as [name, outcome] (name)}
                <span class="roll-card__outcome">
                  <span class="roll-card__outcome-name">{name}:</span> {outcome}
                </span>
              {/each}
            </div>
          {/if}

          {#if diceBreakdown(roll).length}
            <div class="roll-card__dice">
              {#each diceBreakdown(roll) as group (group.die)}
                <span class="roll-card__group">
                  <span class="roll-card__die-name">{group.die}</span>
                  <span class="roll-card__values">
                    {#each group.dice as die}
                      <span
                        class="roll-card__value"
                        class:roll-card__value--dropped={die.dropped}
                        title={die.dropped
                          ? `descartado por ${die.dropped_by}`
                          : `${group.die}: ${die.face}`}
                      >
                        {die.dropped ? `(${die.face})` : die.face}
                      </span>
                    {/each}
                  </span>
                </span>
              {/each}
            </div>
          {/if}
        </article>
      {/each}
    </div>
  {/if}
</div>

<style>
  .roll-feed {
    display: flex;
    flex-direction: column;
    gap: var(--vtt-space-3);
    padding: var(--vtt-space-3);
    overflow-y: auto;
    flex: 1;
    min-height: 0;
  }

  .roll-feed__empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: var(--vtt-space-2);
    padding: var(--vtt-space-6) var(--vtt-space-3);
    color: var(--vtt-text-muted);
    font-size: var(--vtt-text-sm);
    text-align: center;
  }

  .roll-feed__empty p {
    margin: 0;
  }

  .roll-feed__list {
    display: flex;
    flex-direction: column;
    gap: var(--vtt-space-2);
  }

  .roll-card {
    display: flex;
    flex-direction: column;
    gap: var(--vtt-space-1);
    padding: var(--vtt-space-3);
    background: var(--vtt-bg-surface-2);
    border: 1px solid var(--vtt-border);
    border-left: 2px solid var(--vtt-accent-warning);
    border-radius: var(--vtt-radius-sm);
  }

  .roll-card--private {
    border-left-color: var(--vtt-accent-info);
    background: linear-gradient(90deg, rgb(56 189 248 / 0.08), var(--vtt-bg-surface-2) 45%);
  }

  .roll-card__meta {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: var(--vtt-space-2);
    font-size: var(--vtt-text-xs);
    color: var(--vtt-text-muted);
  }

  .roll-card__who {
    display: flex;
    align-items: center;
    gap: var(--vtt-space-2);
    flex-wrap: wrap;
  }

  .roll-card__author {
    font-weight: var(--vtt-font-semibold);
    color: var(--vtt-text-main);
  }

  .roll-card__private {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    color: var(--vtt-accent-info);
    font-weight: var(--vtt-font-semibold);
  }

  .roll-card__time {
    font-family: var(--vtt-font-mono);
  }

  .roll-card__headline {
    display: flex;
    align-items: baseline;
    gap: var(--vtt-space-2);
    flex-wrap: wrap;
  }

  .roll-card__formula {
    font-family: var(--vtt-font-mono);
    font-size: var(--vtt-text-sm);
    color: var(--vtt-text-muted);
  }

  .roll-card__total {
    font-family: var(--vtt-font-mono);
    font-size: var(--vtt-text-xl);
    font-weight: var(--vtt-font-bold);
    color: var(--vtt-accent-warning);
  }

  .roll-card__outcomes {
    display: flex;
    flex-wrap: wrap;
    gap: var(--vtt-space-1);
  }

  .roll-card__outcome {
    font-size: var(--vtt-text-xs);
    color: var(--vtt-accent-info);
    background: var(--vtt-bg-dark);
    border-radius: var(--vtt-radius-sm);
    padding: 0 var(--vtt-space-2);
  }

  .roll-card__outcome-name {
    color: var(--vtt-text-muted);
    font-family: var(--vtt-font-mono);
  }

  .roll-card__dice {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .roll-card__group {
    display: flex;
    align-items: baseline;
    gap: var(--vtt-space-2);
    font-size: var(--vtt-text-xs);
  }

  .roll-card__die-name {
    font-family: var(--vtt-font-mono);
    color: var(--vtt-text-muted);
    min-width: 2.2em;
  }

  .roll-card__values {
    display: flex;
    flex-wrap: wrap;
    gap: var(--vtt-space-1);
  }

  .roll-card__value {
    font-family: var(--vtt-font-mono);
    background: var(--vtt-bg-dark);
    border: 1px solid var(--vtt-border);
    border-radius: var(--vtt-radius-sm);
    padding: 0 var(--vtt-space-1);
    color: var(--vtt-text-main);
  }

  .roll-card__value--dropped {
    color: var(--vtt-text-dim);
    text-decoration: line-through;
  }
</style>
