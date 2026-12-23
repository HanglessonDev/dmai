<script>
  import { Map, Users, BookOpen, Image, Sword } from "lucide-svelte";

  let { active = $bindable("map") } = $props();

  const ICONS = {
    map: Map,
    actors: Users,
    journal: BookOpen,
    assets: Image,
    initiative: Sword,
  };

  const LABELS = {
    map: "Mapa",
    actors: "Atores",
    journal: "Diário",
    assets: "Assets",
    initiative: "Iniciativa",
  };

  const ITEMS = Object.entries(ICONS).map(([id, Icon]) => ({ id, Icon }));
</script>

<aside class="vtt-sidebar vtt-sidebar--collapsed">
  <nav class="vtt-nav">
    {#each ITEMS as { id, Icon } (id)}
      <button
        class="nav-item"
        class:nav-item--active={active === id}
        title={LABELS[id]}
        aria-label={LABELS[id]}
        onclick={() => (active = id)}
      >
        <Icon size={20} strokeWidth={2} class="nav-item__icon" />
      </button>
    {/each}
  </nav>
</aside>
