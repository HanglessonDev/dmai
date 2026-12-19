<script>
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
      <span class="connection-dot{DOT[connection] ?? ''}"></span>
      <span>{LABEL[connection] ?? connection}</span>
    </div>
    <button class="btn btn--ghost btn--icon" title="Configurações">⚙</button>
    <button class="btn btn--primary btn--sm">Nova Campanha</button>
  </div>
</header>
