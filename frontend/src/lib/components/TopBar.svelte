<script>
  import { Settings, Plus, Wifi } from "lucide-svelte";

  let { connection = "connecting" } = $props();

  const LABEL = {
    online: "Conectado",
    connecting: "Conectando…",
    reconnecting: "Reconectando…",
    offline: "Desconectado",
  };

  const DOT = {
    online: "",
    connecting: " connection-dot--warn",
    reconnecting: " connection-dot--warn",
    offline: " connection-dot--error",
  };
</script>

<header class="vtt-topbar">
  <div class="vtt-topbar__brand">Caverna VTT</div>

  <div class="vtt-topbar__actions">
    <div class="connection-status" title={LABEL[connection] ?? connection}>
      <Wifi size={20} strokeWidth={2} />
      <span class="connection-dot{DOT[connection] ?? ''}"></span>
      <span>{LABEL[connection] ?? connection}</span>
    </div>
    <button class="btn btn--ghost btn--icon" title="Configurações" aria-label="Configurações">
      <Settings size={20} strokeWidth={2} />
    </button>
    <button class="btn btn--primary btn--sm" aria-label="Nova Campanha">
      <Plus size={20} strokeWidth={2} /> Nova Campanha
    </button>
  </div>
</header>

<style>
  .vtt-topbar__actions .btn--primary {
    display: inline-flex;
    align-items: center;
    gap: var(--vtt-space-2);
  }
</style>
