<script>
  import { onMount } from "svelte";
  import TopBar from "./lib/components/TopBar.svelte";
  import Sidebar from "./lib/components/Sidebar.svelte";
  import TableCanvas from "./lib/components/TableCanvas.svelte";
  import RightPanel from "./lib/components/RightPanel.svelte";
  import BottomBar from "./lib/components/BottomBar.svelte";
  import { createSocket } from "./lib/ws.js";
  import { auth, loadSession } from "./lib/stores/auth.svelte.js";
  import { applyResult, replaceHistory, rolls } from "./lib/stores/rolls.svelte.js";

  let isGm = $derived(auth.role === "gm");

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

  /** @type {{ request_id: string, expr: string } | null} */
  let pendingRoll = $state(null);
  let rollError = $state("");
  let requestSeq = 0;

  /** @type {{ send: (m: object) => boolean, close: () => void } | null} */
  let socket = null;
  let messageSeq = 0;

  function pushMessage(message) {
    messageSeq += 1;
    messages.push({ id: `m${Date.now()}-${messageSeq}`, ...message });
  }

  async function loadHistory() {
    try {
      const response = await fetch("/api/modules/dice/rolls?limit=50");
      if (!response.ok) return;
      replaceHistory(await response.json());
    } catch {
      // Sem conexão: o próximo "online" tenta de novo.
    }
  }

  /** Envia `dice.roll`; o resultado volta pelo broadcast `dice.result`. */
  function requestRoll(expr, visibility = "public") {
    if (connection !== "online") {
      rollError = "sem conexão com o servidor";
      return;
    }
    requestSeq += 1;
    const request_id = `c-${Date.now().toString(36)}-${requestSeq}`;
    const targetVisibility = visibility === "gm_only" && isGm ? "gm_only" : "public";
    pendingRoll = { request_id, expr };
    rollError = "";
    const sent = socket?.send({
      type: "dice.roll",
      request_id,
      expr,
      visibility: targetVisibility,
    });
    if (!sent) {
      pendingRoll = null;
      rollError = "sem conexão com o servidor";
    }
  }

  /** Login/logout de Mestre muda o papel no servidor: reabre o WS e recarrega o feed. */
  function handleRoleChange() {
    pendingRoll = null;
    rollError = "";
    socket?.reconnect();
    loadHistory();
  }

  function quickRoll() {
    requestRoll("1d20");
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
    loadSession();
    socket = createSocket({
      onStatus: (status) => {
        connection = status;
        if (status === "online") {
          rollError = "";
          loadHistory();
        } else if (status === "offline" && pendingRoll) {
          pendingRoll = null;
          rollError = "conexão perdida — tente novamente";
        }
      },
      onMessage: (payload) => {
        if (payload.type === "welcome") {
          pushMessage({ kind: "system", text: payload.text ?? "Conectado ao servidor." });
        } else if (payload.type === "chat") {
          pushMessage({ kind: "chat", author: payload.author ?? "Servidor", text: payload.text });
        } else if (payload.type === "dice.result") {
          applyResult(payload);
          if (pendingRoll && payload.request_id === pendingRoll.request_id) {
            pendingRoll = null;
            rollError = "";
            rightTab = "rolls";
          }
        } else if (payload.type === "dice.error") {
          if (!payload.request_id || pendingRoll?.request_id === payload.request_id) {
            pendingRoll = null;
            rollError = payload.message || "erro ao rolar";
          }
        }
      },
    });

    return () => socket?.close();
  });
</script>

<div class="vtt-app">
  <div class="sr-only" aria-live="polite" aria-atomic="true">
    {rolls.announcement}
  </div>
  <TopBar {connection} onrolechange={handleRoleChange} />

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

  <BottomBar
    {initiative}
    {turnIndex}
    onroll={requestRoll}
    onnext={nextTurn}
    rollBusy={pendingRoll !== null}
    {rollError}
    rollDisabled={connection !== "online"}
    {isGm}
  />
</div>
