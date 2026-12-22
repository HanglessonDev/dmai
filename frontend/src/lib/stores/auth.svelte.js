/**
 * Sessão/papel do usuário (GM x jogador). O servidor é a fonte de verdade:
 * o cookie HttpOnly assinado define o papel, e aqui só espelhamos o estado
 * retornado por `/api/auth/session`. Módulos futuros podem ler `auth.role`.
 */
export const auth = $state({
  role: "player",
  configured: false,
  setupAllowed: false,
  ready: false,
});

function applySession(session) {
  auth.role = session?.role === "gm" ? "gm" : "player";
  auth.configured = Boolean(session?.gm_configured);
  auth.setupAllowed = Boolean(session?.setup_allowed);
  auth.ready = true;
}

function errorMessage(data, fallback) {
  const detail = data?.detail;
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    return detail.message || detail.code || fallback;
  }
  return fallback;
}

export async function loadSession() {
  try {
    const response = await fetch("/api/auth/session");
    if (!response.ok) return;
    applySession(await response.json());
  } catch {
    // Sem servidor: permanece como jogador.
  }
}

async function postAuth(path, body) {
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body ?? {}),
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      return { ok: false, error: errorMessage(data, "não foi possível continuar") };
    }
    applySession(data);
    return { ok: true, error: "" };
  } catch {
    return { ok: false, error: "sem conexão com o servidor" };
  }
}

export function setupGm(password) {
  return postAuth("/api/auth/gm/setup", { password });
}

export function loginGm(password) {
  return postAuth("/api/auth/gm/login", { password });
}

export function logoutGm() {
  return postAuth("/api/auth/gm/logout", {});
}
