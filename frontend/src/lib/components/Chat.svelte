<script>
  import { MessageCircle, Send } from "lucide-svelte";

  let { messages = [], onsend = () => {} } = $props();

  let draft = $state("");
  /** @type {HTMLElement | null} */
  let scroller = $state(null);

  $effect(() => {
    messages.length;
    if (scroller) scroller.scrollTop = scroller.scrollHeight;
  });

  function submit() {
    const text = draft.trim();
    if (!text) return;
    onsend(text);
    draft = "";
  }
</script>

<div class="chat">
  <div class="chat__messages" bind:this={scroller}>
    {#each messages as message, index (message.id ?? index)}
      {#if message.kind === "roll"}
        <div class="chat__message chat__message--roll">
          <span class="chat__author">{message.author}</span>
          <span class="chat__content chat__roll">{message.text}</span>
        </div>
      {:else if message.kind === "system"}
        <div class="chat__message chat__message--system">
          <span class="chat__content">{message.text}</span>
        </div>
      {:else}
        <div class="chat__message">
          <span class="chat__author">{message.author}</span>
          <span class="chat__content">{message.text}</span>
        </div>
      {/if}
    {/each}
  </div>

  <div class="chat__input">
    <input
      class="input"
      placeholder="Mensagem…"
      bind:value={draft}
      onkeydown={(event) => {
        if (event.key === "Enter") submit();
      }}
    />
    <button class="btn btn--primary btn--sm" onclick={submit} aria-label="Enviar mensagem">
      <Send size={20} strokeWidth={2} />
    </button>
  </div>
</div>

<style>
  .chat__message--system .chat__content {
    color: var(--vtt-text-dim);
    font-size: var(--vtt-text-xs);
    font-style: italic;
  }

  .chat__message--roll {
    background: var(--vtt-bg-surface-2);
    border-left: 2px solid var(--vtt-accent-warning);
    padding: var(--vtt-space-2) var(--vtt-space-3);
    border-radius: var(--vtt-radius-sm);
  }

  .chat__roll {
    font-family: var(--vtt-font-mono);
    font-size: var(--vtt-text-xs);
    color: var(--vtt-accent-warning);
  }

  .chat__input .btn {
    padding: var(--vtt-space-2) var(--vtt-space-3);
    gap: 0;
  }
</style>
