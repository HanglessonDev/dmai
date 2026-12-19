<script>
  import { onMount } from "svelte";
  import TopBar from "./lib/components/TopBar.svelte";
  import Sidebar from "./lib/components/Sidebar.svelte";
  import TableCanvas from "./lib/components/TableCanvas.svelte";
  import RightPanel from "./lib/components/RightPanel.svelte";
  import BottomBar from "./lib/components/BottomBar.svelte";
  import { createSocket } from "./lib/ws.js";

  let tokens = $state([
    { id: "t1", name: "Goblin Batedor", x: 240, y: 200, hp: 14, maxHp: 14, kind: "enemy" },
    { id: "t2", name: "Alaric", x: 480, y: 320, hp: 22, maxHp: 30, kind: "player" },
    { id: "t3", name: "Sombra", x: 320, y: 460, hp: 8, maxHp: 8, kind: "neutral" },
  ]);

  let selectedId = $state("t1");
  let selected = $derived(tokens.find((token) => token.id === selectedId) ?? null);

  let initiative = $state([
    { id: "i1", name: "Alaric", value: 19 },
    { id: "i2", name: "Goblin Batedor", value: 12 },
    { id: "i3", name: "Sombra", value: 7 },
  ]);
  let turnIndex = $state(0);

  let messages = $state([
    { id: "m0", kind: "system", text: "Bem-vindo à Caverna VTT." },
  ]);

  let connection = $state("connecting");
  let activeNav = $state("map");
  let rightTab = $state("inspector");

  /** @type {{ send: (m: object) => boolean, close: () => void } | null} */
  let socket = null;
  let messageSeq = 0;

  function pushMessage(message) {
    messageSeq += 1;
    messages.push({ id: `m${Date.now()}-${messageSeq}`, ...message });
  }

  function handleRoll(result) {
    pushMessage({
      kind: "roll",
      author: "Você",
      text: result.text,
      total: result.total,
    });
    socket?.send({ type: "roll", expression: result.text });
  }

  function quickRoll(token) {
    handleRoll({
      text: `${token.name}: 1d20 → ${1 + Math.floor(Math.random() * 20)}`,
      total: 0,
    });
  }

  function sendChat(text) {
    pushMessage({ kind: "chat", author: "Você", text });
    socket?.send({ type: "chat", text });
  }

  function nextTurn() {
    if (!initiative.length) return;
    turnIndex = (turnIndex + 1) % initiative.length;
  }

  onMount(() => {
    socket = createSocket({
      onStatus: (status) => {
        connection = status;
      },
      onMessage: (payload) => {
        if (payload.type === "welcome") {
          pushMessage({ kind: "system", text: payload.text ?? "Conectado ao servidor." });
        } else if (payload.type === "chat") {
          pushMessage({ kind: "chat", author: payload.author ?? "Servidor", text: payload.text });
        }
      },
    });

    return () => socket?.close();
  });
</script>

<div class="vtt-app">
  <TopBar {connection} />

  <div class="vtt-main">
    <Sidebar bind:active={activeNav} />
    <TableCanvas {tokens} bind:selectedId />
    <RightPanel
      token={selected}
      {messages}
      bind:tab={rightTab}
      onsend={sendChat}
      onquickroll={quickRoll}
    />
  </div>

  <BottomBar {initiative} {turnIndex} onroll={handleRoll} onnext={nextTurn} />
</div>
