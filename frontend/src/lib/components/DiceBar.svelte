<script>
  import { DICE, roll } from "../dice.js";
  import { Dice2 } from "lucide-svelte";

  let { onroll = () => {} } = $props();

  let expression = $state("");
  let error = $state("");

  function fire(value) {
    const result = roll(value);
    if (!result.ok) {
      error = result.error;
      return;
    }
    error = "";
    onroll(result);
  }

  function submit() {
    const value = expression.trim();
    if (!value) return;
    fire(value);
    expression = "";
  }
</script>

<div class="dice-wrap">
  <div class="dice-bar">
    {#each DICE as faces (faces)}
      <button class="dice-btn" title={`Rolar 1d${faces}`} onclick={() => fire(`1d${faces}`)}>
        d{faces === 100 ? "%" : faces}
      </button>
    {/each}
  </div>

  <div class="dice-input">
    <input
      class="input dice-expression"
      class:input--error={error}
      placeholder="2d6 + 3"
      bind:value={expression}
      onkeydown={(event) => {
        if (event.key === "Enter") submit();
      }}
      aria-label="Expressão de dados"
      aria-invalid={error ? "true" : "false"}
    />
    <button class="btn btn--primary btn--sm" onclick={submit} aria-label="Rolar dados">
      <Dice2 size={20} strokeWidth={2} /> Rolar
    </button>
  </div>

  {#if error}
    <span class="dice-error" role="alert">{error}</span>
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

  .dice-error {
    font-size: var(--vtt-text-xs);
    color: var(--vtt-accent-danger);
  }
</style>
