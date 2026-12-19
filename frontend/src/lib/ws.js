/**
 * Cliente WebSocket com reconexão exponencial.
 * Protocolo: JSON { type, ...payload } — o dispatcher do servidor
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

    try {
      socket = new WebSocket(url());
    } catch {
      scheduleReconnect();
      return;
    }

    socket.addEventListener("open", () => {
      attempts = 0;
      setStatus("online");
    });

    socket.addEventListener("message", (event) => {
      let payload;
      try {
        payload = JSON.parse(event.data);
      } catch {
        return;
      }
      onMessage?.(payload);
    });

    socket.addEventListener("close", () => {
      setStatus("offline");
      scheduleReconnect();
    });

    socket.addEventListener("error", () => {
      socket?.close();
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

  function close() {
    closedByUser = true;
    clearTimeout(timer);
    socket?.close();
  }

  connect();

  return { send, close };
}
