/**
 * Cliente WebSocket com reconexão exponencial.
 * Protocolo: JSON { type, ...payload } - o dispatcher do servidor
 * roteia por `type` (ver ADR 0001, item 8).
 */

const BASE_DELAY = 500;
const MAX_DELAY = 10_000;

export function createSocket({ onMessage, onStatus } = {}) {
  /** @type {WebSocket | null} */
  let socket = null;
  let attempts = 0;
  let closedByUser = false;
  let timer = null;

  function url() {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    return `${scheme}://${location.host}/ws`;
  }

  function setStatus(status) {
    onStatus?.(status);
  }

  function connect() {
    if (closedByUser) return;
    setStatus(attempts === 0 ? "connecting" : "reconnecting");

    let current;
    try {
      current = new WebSocket(url());
    } catch {
      scheduleReconnect();
      return;
    }
    socket = current;

    current.addEventListener("open", () => {
      if (socket !== current) return;
      attempts = 0;
      setStatus("online");
    });

    current.addEventListener("message", (event) => {
      if (socket !== current) return;
      let payload;
      try {
        payload = JSON.parse(event.data);
      } catch {
        return;
      }
      onMessage?.(payload);
    });

    current.addEventListener("close", () => {
      if (socket !== current) return;
      setStatus("offline");
      scheduleReconnect();
    });

    current.addEventListener("error", () => {
      if (socket !== current) return;
      current.close();
    });
  }

  function scheduleReconnect() {
    if (closedByUser) return;
    const delay = Math.min(BASE_DELAY * 2 ** attempts, MAX_DELAY);
    attempts += 1;
    clearTimeout(timer);
    timer = setTimeout(connect, delay);
  }

  /** @param {object} message */
  function send(message) {
    if (socket?.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify(message));
    return true;
  }

  /** Fecha a conexão atual e abre outra (ex.: após login/logout de Mestre). */
  function reconnect() {
    closedByUser = false;
    attempts = 0;
    clearTimeout(timer);
    const previous = socket;
    socket = null;
    try {
      previous?.close();
    } catch {
      // socket já fechado
    }
    connect();
  }

  function close() {
    closedByUser = true;
    clearTimeout(timer);
    const previous = socket;
    socket = null;
    try {
      previous?.close();
    } catch {
      // socket já fechado
    }
  }

  connect();

  return { send, reconnect, close };
}
