<script>
  import { SkipForward } from "lucide-svelte";

  import DiceBar from "./DiceBar.svelte";
  import Initiative from "./Initiative.svelte";

  let {
    initiative = [],
    turnIndex = 0,
    onroll = () => {},
    onnext = () => {},
  } = $props();
</script>

<footer class="vtt-bottom-bar">
  <DiceBar {onroll} />
  <Initiative items={initiative} {turnIndex} {onnext} />
  <button class="btn btn--secondary btn--sm" onclick={onnext} title="Próximo turno">
    <SkipForward size={20} strokeWidth={2} /> Próximo
  </button>
</footer>

<style>
  .vtt-bottom-bar button.btn--secondary {
    margin-left: auto;
    display: inline-flex;
    align-items: center;
    gap: var(--vtt-space-2);
  }
</style>
