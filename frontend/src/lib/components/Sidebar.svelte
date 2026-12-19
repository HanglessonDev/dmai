<script>
  let { active = $bindable("map") } = $props();

  const ITEMS = [
    { id: "map", icon: "🗺️", label: "Mapa" },
    { id: "actors", icon: "👤", label: "Atores" },
    { id: "journal", icon: "📔", label: "Diário" },
    { id: "assets", icon: "🖼️", label: "Assets" },
    { id: "initiative", icon: "⚔️", label: "Iniciativa" },
  ];
</script>

<aside class="vtt-sidebar vtt-sidebar--collapsed">
  <nav class="vtt-nav">
    {#each ITEMS as item (item.id)}
      <button
        class="nav-item"
        class:nav-item--active={active === item.id}
        title={item.label}
        aria-label={item.label}
        onclick={() => (active = item.id)}
      >
        <span class="nav-item__icon">{item.icon}</span>
      </button>
    {/each}
  </nav>
</aside>
