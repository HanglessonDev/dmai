<script>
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
</footer>
