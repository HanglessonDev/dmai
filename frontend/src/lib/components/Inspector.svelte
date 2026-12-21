<script>
  import { User, Heart, Sword, MoveHorizontal, Trash2 } from "lucide-svelte";

  let { token = null, onturn = () => {} } = $props();

  function setHp(value) {
    if (!token) return;
    const next = Number(value);
    if (Number.isNaN(next)) return;
    token.hp = Math.max(0, Math.min(token.maxHp, next));
  }</script>

<div class="inspector">
  {#if token}
    <div class="inspector__section">
      <div class="inspector__title">Token selecionado</div>

      <label class="label" for="token-name">Nome</label>
      <div class="field-input">
        <User size={20} strokeWidth={2} class="field-icon" />
        <input id="token-name" class="input" bind:value={token.name} />
      </div>

      <div class="field-row">
        <div>
          <label class="label" for="token-hp">PV</label>
          <div class="field-input">
            <Heart size={20} strokeWidth={2} class="field-icon" />
            <input
              id="token-hp"
              class="input"
              type="number"
              min="0"
              max={token.maxHp}
              value={token.hp}
              oninput={(event) => setHp(event.currentTarget.value)}
            />
          </div>
        </div>
        <div>
          <label class="label" for="token-maxhp">PV máx.</label>
          <div class="field-input">
            <Heart size={20} strokeWidth={2} class="field-icon field-icon--muted" />
            <input id="token-maxhp" class="input" type="number" min="1" bind:value={token.maxHp} />
          </div>
        </div>
      </div>

      <div class="hp-track">
        <div
          class="hp-track__fill"
          style="width:{Math.max(0, Math.min(100, (token.hp / token.maxHp) * 100))}%"
        ></div>
      </div>
    </div>

    <div class="inspector__section">
      <div class="inspector__title">Ações rápidas</div>
      <button class="btn btn--primary" style="width:100%" onclick={() => onturn(token)} aria-label="Rolar ataque do token">
        <Sword size={20} strokeWidth={2} /> Ataque
      </button>
      <button class="btn btn--secondary" style="width:100%; margin-top: var(--vtt-space-2);" aria-label="Mover token">
        <MoveHorizontal size={20} strokeWidth={2} /> Mover
      </button>
      <button class="btn btn--ghost" style="width:100%; margin-top: var(--vtt-space-2);" aria-label="Remover token da cena">
        <Trash2 size={20} strokeWidth={2} /> Remover
      </button>
    </div>
  {:else}
    <div class="inspector__empty">
      <div class="inspector__title">Nenhum token selecionado</div>
      <p class="text-muted">Clique em um token na mesa para editar seus atributos.</p>
    </div>
  {/if}
</div>

<style>
  .field-input {
    display: flex;
    align-items: center;
    gap: var(--vtt-space-2);
  }

  .field-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--vtt-space-3);
    margin-top: var(--vtt-space-3);
  }

  .hp-track {
    margin-top: var(--vtt-space-3);
    height: 6px;
    background: var(--vtt-bg-dark);
    border: 1px solid var(--vtt-border);
    border-radius: var(--vtt-radius-sm);
    overflow: hidden;
  }

  .hp-track__fill {
    height: 100%;
    background: var(--vtt-accent-success);
    transition: width var(--vtt-transition-fast);
  }

  .inspector__empty p {
    font-size: var(--vtt-text-sm);
    line-height: 1.5;
  }

  .btn {
    display: inline-flex;
    align-items: center;
    gap: var(--vtt-space-2);
  }
</style>
