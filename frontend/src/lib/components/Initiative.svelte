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
</div>
