<script>
  import { DICE, validateExpression } from "../dice.js";
  import { Dice2 } from "lucide-svelte";

  let {
    onsend = () => {},
    busy = false,
    error = "",
    disabled = false,
  } = $props();

  let expression = $state("");
  let localError = $state("");
  /** @type {HTMLInputElement | null} */
  let inputRef = $state(null);

  let shownError = $derived(localError || error);
  let locked = $derived(busy || disabled);

  $effect(() => {
    if (shownError && inputRef) inputRef.focus();
  });

  function fire(value) {
    if (locked) return;
    const result = validateExpression(value);
    if (!result.ok) {
      localError = result.error;
      return;
    }
    localError = "";
    onsend(result.expr);
  }

  function submit() {
    if (locked) return;
    const value = expression.trim();
    if (!value) {
      localError = "expressão vazia";
      return;
    }
    fire(value);
    expression = "";
  }
</script>

<div class="dice-wrap">
  <div class="dice-bar">
    {#each DICE as faces (faces)}
      <button
        class="dice-btn"
        title={disabled ? "sem conexão" : `Rolar 1d${faces}`}
        disabled={locked}
        onclick={() => fire(`1d${faces}`)}
      >
        d{faces === 100 ? "%" : faces}
      </button>
    {/each}
  </div>

  <div class="dice-input">
    <input
      class="input dice-expression"
      class:input--error={shownError}
      placeholder="2d6 + 3"
      bind:this={inputRef}
      bind:value={expression}
      disabled={locked}
      oninput={() => (localError = "")}
      onkeydown={(event) => {
        if (event.key === "Enter") submit();
      }}
      aria-label="Expressão de dados"
      aria-invalid={shownError ? "true" : "false"}
      aria-describedby={shownError ? "dice-error" : undefined}
    />
    <button
      class="btn btn--primary btn--sm"
      onclick={submit}
      disabled={locked}
      aria-label="Rolar dados"
      aria-busy={busy ? "true" : "false"}
      title={disabled ? "sem conexão" : busy ? "Rolando…" : "Rolar dados"}
    >
      <Dice2 size={20} strokeWidth={2} class={busy ? "dice-spin" : ""} />
      {busy ? "Rolando…" : "Rolar"}
    </button>
  </div>

  {#if shownError}
    <span class="dice-error" id="dice-error" role="alert">{shownError}</span>
  {/if}
</div>

<style>
  .dice-wrap {
    display: flex;
    align-items: center;
    gap: var(--vtt-space-2);
    flex-wrap: wrap;
  }

  .dice-input {
    display: flex;
    gap: var(--vtt-space-1);
  }

  .dice-expression {
    width: 130px;
  }

  .dice-wrap button:disabled,
  .dice-wrap input:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .dice-error {
    font-size: var(--vtt-text-xs);
    color: var(--vtt-accent-danger);
  }

  :global(.dice-spin) {
    animation: dice-spin 800ms linear infinite;
  }

  @keyframes dice-spin {
    to {
      transform: rotate(360deg);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    :global(.dice-spin) {
      animation: none;
    }
  }
</style>
