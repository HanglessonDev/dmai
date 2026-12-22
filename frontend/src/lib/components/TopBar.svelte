<script>
  import { Crown, LogIn, LogOut, Settings, Plus, User, Wifi, X } from "lucide-svelte";
  import { auth, loginGm, logoutGm, setupGm } from "../stores/auth.svelte.js";

  let { connection = "connecting", onrolechange = () => {} } = $props();

  const LABEL = {
    online: "Conectado",
    connecting: "Conectando.",
    reconnecting: "Reconectando.",
    offline: "Desconectado",
  };

  const DOT = {
    online: "",
    connecting: " connection-dot--warn",
    reconnecting: " connection-dot--warn",
    offline: " connection-dot--error",
  };

  let dialogOpen = $state(false);
  let password = $state("");
  let confirm = $state("");
  let busy = $state(false);
  let error = $state("");
  /** @type {HTMLInputElement | null} */
  let passwordRef = $state(null);

  const isGm = $derived(auth.role === "gm");

  $effect(() => {
    if (dialogOpen && passwordRef) passwordRef.focus();
  });

  function openDialog() {
    password = "";
    confirm = "";
    error = "";
    busy = false;
    dialogOpen = true;
  }

  function closeDialog() {
    if (busy) return;
    dialogOpen = false;
    password = "";
    confirm = "";
    error = "";
  }

  async function submitRole(event) {
    event.preventDefault();
    if (busy) return;
    error = "";
    if (!auth.configured) {
      if (password.length < 4) {
        error = "a senha precisa ter pelo menos 4 caracteres";
        return;
      }
      if (password !== confirm) {
        error = "as senhas não conferem";
        return;
      }
    } else if (!password) {
      error = "digite a senha do mestre";
      return;
    }
    busy = true;
    const result = auth.configured
      ? await loginGm(password)
      : await setupGm(password);
    busy = false;
    if (!result.ok) {
      error = result.error;
      return;
    }
    dialogOpen = false;
    password = "";
    confirm = "";
    onrolechange();
  }

  async function leaveGm() {
    if (busy) return;
    busy = true;
    error = "";
    const result = await logoutGm();
    busy = false;
    if (!result.ok) {
      error = result.error;
      return;
    }
    dialogOpen = false;
    onrolechange();
  }
</script>

<header class="vtt-topbar">
  <div class="vtt-topbar__brand">Caverna VTT</div>

  <div class="vtt-topbar__actions">
    <button
      class="role-badge"
      class:role-badge--gm={isGm}
      title={isGm ? "Você está como Mestre" : "Você está como Jogador — clique para entrar como Mestre"}
      aria-label={isGm ? "Mestre" : "Jogador"}
      onclick={openDialog}
    >
      {#if isGm}
        <Crown size={16} strokeWidth={2} />
        Mestre
      {:else}
        <User size={16} strokeWidth={2} />
        Jogador
      {/if}
    </button>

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

  {#if dialogOpen}
    <div class="role-modal">
      <div
        class="role-modal__card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="role-dialog-title"
      >
        <button
          class="btn btn--ghost btn--icon role-modal__close"
          type="button"
          onclick={closeDialog}
          aria-label="Fechar"
          disabled={busy}
        >
          <X size={20} strokeWidth={2} />
        </button>

        {#if isGm}
          <h2 class="role-modal__title" id="role-dialog-title">
            <Crown size={20} strokeWidth={2} /> Modo Mestre ativo
          </h2>
          <p class="role-modal__text">
            Rolagens “Só para mim” ficam visíveis apenas para o Mestre — os jogadores
            não recebem nem o resultado nem o histórico dessas rolagens.
          </p>
          {#if error}
            <p class="role-modal__error" role="alert">{error}</p>
          {/if}
          <div class="role-modal__actions">
            <button
              class="btn btn--secondary btn--sm"
              type="button"
              onclick={leaveGm}
              disabled={busy}
            >
              <LogOut size={16} strokeWidth={2} /> Sair do modo Mestre
            </button>
          </div>
        {:else if !auth.configured}
          {#if auth.setupAllowed}
            <h2 class="role-modal__title" id="role-dialog-title">
              <Crown size={20} strokeWidth={2} /> Entrar como Mestre
            </h2>
            <p class="role-modal__text">
              Defina a senha do Mestre. Ela fica guardada no servidor e será pedida
              em outros dispositivos.
            </p>
            <form class="role-modal__form" onsubmit={submitRole}>
              <label class="label" for="gm-password">Senha do Mestre</label>
              <input
                id="gm-password"
                class="input"
                type="password"
                bind:this={passwordRef}
                bind:value={password}
                autocomplete="new-password"
                disabled={busy}
              />
              <label class="label" for="gm-confirm">Confirmar senha</label>
              <input
                id="gm-confirm"
                class="input"
                type="password"
                bind:value={confirm}
                autocomplete="new-password"
                disabled={busy}
              />
              {#if error}
                <p class="role-modal__error" role="alert">{error}</p>
              {/if}
              <div class="role-modal__actions">
                <button class="btn btn--primary btn--sm" type="submit" disabled={busy}>
                  <LogIn size={16} strokeWidth={2} />
                  {busy ? "Salvando." : "Definir senha e entrar"}
                </button>
              </div>
            </form>
          {:else}
            <h2 class="role-modal__title" id="role-dialog-title">
              <Crown size={20} strokeWidth={2} /> Mestre não configurado
            </h2>
            <p class="role-modal__text">
              Abra o Caverna no computador onde o servidor roda (localhost) para definir
              a senha do Mestre. Depois é só entrar com ela de qualquer dispositivo.
            </p>
          {/if}
        {:else}
          <h2 class="role-modal__title" id="role-dialog-title">
            <Crown size={20} strokeWidth={2} /> Entrar como Mestre
          </h2>
          <p class="role-modal__text">
            Digite a senha do Mestre para ver rolagens privadas e usar as opções de Mestre.
          </p>
          <form class="role-modal__form" onsubmit={submitRole}>
            <label class="label" for="gm-password">Senha do Mestre</label>
            <input
              id="gm-password"
              class="input"
              type="password"
              bind:this={passwordRef}
              bind:value={password}
              autocomplete="current-password"
              disabled={busy}
            />
            {#if error}
              <p class="role-modal__error" role="alert">{error}</p>
            {/if}
            <div class="role-modal__actions">
              <button class="btn btn--primary btn--sm" type="submit" disabled={busy}>
                <LogIn size={16} strokeWidth={2} />
                {busy ? "Entrando." : "Entrar como Mestre"}
              </button>
            </div>
          </form>
        {/if}
      </div>
    </div>
  {/if}
</header>

<style>
  .vtt-topbar__actions {
    align-items: center;
  }

  .vtt-topbar__actions .btn--primary {
    display: inline-flex;
    align-items: center;
    gap: var(--vtt-space-2);
  }

  .role-badge {
    display: inline-flex;
    align-items: center;
    gap: var(--vtt-space-1);
    padding: var(--vtt-space-1) var(--vtt-space-2);
    font-family: var(--vtt-font-sans);
    font-size: var(--vtt-text-xs);
    font-weight: var(--vtt-font-semibold);
    color: var(--vtt-text-muted);
    background: transparent;
    border: 1px solid var(--vtt-border);
    border-radius: var(--vtt-radius-sm);
    cursor: pointer;
    transition: color var(--vtt-transition-fast), border-color var(--vtt-transition-fast),
      background-color var(--vtt-transition-fast);
  }

  .role-badge:hover {
    color: var(--vtt-text-main);
    background: var(--vtt-bg-surface-2);
  }

  .role-badge--gm {
    color: var(--vtt-accent-warning);
    border-color: var(--vtt-accent-warning);
    background: rgb(251 191 36 / 0.08);
  }

  .role-modal {
    position: fixed;
    inset: 0;
    z-index: 1000;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: var(--vtt-space-4);
    background: rgb(0 0 0 / 0.6);
  }

  .role-modal__card {
    position: relative;
    width: min(420px, 100%);
    padding: var(--vtt-space-6);
    background: var(--vtt-bg-surface);
    border: 1px solid var(--vtt-border);
    border-radius: var(--vtt-radius-md);
    box-shadow: var(--vtt-shadow-lg);
  }

  .role-modal__close {
    position: absolute;
    top: var(--vtt-space-2);
    right: var(--vtt-space-2);
  }

  .role-modal__title {
    display: flex;
    align-items: center;
    gap: var(--vtt-space-2);
    margin: 0 0 var(--vtt-space-3);
    font-family: var(--vtt-font-serif);
    font-size: var(--vtt-text-lg);
    color: var(--vtt-text-main);
  }

  .role-modal__text {
    margin: 0 0 var(--vtt-space-4);
    font-size: var(--vtt-text-sm);
    line-height: 1.5;
    color: var(--vtt-text-muted);
  }

  .role-modal__form {
    display: flex;
    flex-direction: column;
    gap: var(--vtt-space-2);
  }

  .role-modal__form .label {
    margin-bottom: calc(var(--vtt-space-1) * -1);
  }

  .role-modal__error {
    margin: 0;
    font-size: var(--vtt-text-xs);
    color: var(--vtt-accent-danger);
  }

  .role-modal__actions {
    display: flex;
    justify-content: flex-end;
    gap: var(--vtt-space-2);
    margin-top: var(--vtt-space-2);
  }
</style>
