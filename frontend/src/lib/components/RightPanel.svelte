<script>
  import Inspector from "./Inspector.svelte";
  import Chat from "./Chat.svelte";
  import RollFeed from "./RollFeed.svelte";

  let {
    token = null,
    messages = [],
    tab = $bindable("inspector"),
    onsend = () => {},
    onquickroll = () => {},
  } = $props();

  const TABS = [
    { id: "inspector", label: "Inspetor" },
    { id: "chat", label: "Chat" },
    { id: "rolls", label: "Rolagens" },
  ];
</script>

<aside class="vtt-right-panel">
  <div class="panel-tabs" role="tablist">
    {#each TABS as item (item.id)}
      <button
        class="panel-tab"
        class:panel-tab--active={tab === item.id}
        role="tab"
        aria-selected={tab === item.id}
        onclick={() => (tab = item.id)}
      >
        {item.label}
      </button>
    {/each}
  </div>

  {#if tab === "inspector"}
    <Inspector {token} onturn={onquickroll} />
  {:else if tab === "chat"}
    <Chat {messages} {onsend} />
  {:else}
    <RollFeed />
  {/if}
</aside>

<style>
  .panel-tabs {
    display: flex;
    border-bottom: 1px solid var(--vtt-border);
    flex: 0 0 auto;
  }

  .panel-tab {
    flex: 1;
    padding: var(--vtt-space-3);
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    color: var(--vtt-text-muted);
    font-family: var(--vtt-font-sans);
    font-size: var(--vtt-text-xs);
    font-weight: var(--vtt-font-semibold);
    letter-spacing: 0.05em;
    text-transform: uppercase;
    cursor: pointer;
    transition: color var(--vtt-transition-fast), border-color var(--vtt-transition-fast);
  }

  .panel-tab:hover {
    color: var(--vtt-text-main);
  }

  .panel-tab--active {
    color: var(--vtt-accent-primary);
    border-bottom-color: var(--vtt-accent-primary);
  }
</style>
