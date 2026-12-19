<script>
  let { items = [], turnIndex = 0, onnext = () => {} } = $props();
</script>

<div class="initiative-bar">
  <div class="initiative-bar__list">
    {#each items as item, index (item.id)}
      <div
        class="initiative__item"
        class:initiative__item--active={index === turnIndex}
        title={`${item.name} — iniciativa ${item.value}`}
      >
        <span class="initiative__number">{index + 1}</span>
        <span class="initiative__name">{item.name}</span>
        <span class="initiative__value">{item.value}</span>
      </div>
    {/each}
  </div>

  <button class="btn btn--secondary btn--sm" onclick={onnext} title="Próximo turno">
    Próximo →
  </button>
</div>

<style>
  .initiative-bar {
    display: flex;
    align-items: center;
    gap: var(--vtt-space-2);
    min-width: 0;
    flex: 1;
  }

  .initiative-bar__list {
    display: flex;
    gap: var(--vtt-space-1);
    overflow-x: auto;
    min-width: 0;
    padding-bottom: 2px;
  }

  .initiative__item {
    padding: var(--vtt-space-1) var(--vtt-space-2);
    white-space: nowrap;
    font-size: var(--vtt-text-xs);
  }

  .initiative__name {
    max-width: 14ch;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .initiative__value {
    font-family: var(--vtt-font-mono);
    color: var(--vtt-text-muted);
  }

  .initiative__item--active .initiative__value {
    color: var(--vtt-accent-warning);
  }
</style>
