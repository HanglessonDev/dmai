/**
 * Rolagem de dados local (spike). No produto final a rolagem é
 * server-authoritative: o cliente envia a expressão e o servidor
 * devolve o resultado assinado (ver `docs/pesquisa-vtt-ui-ux.md`).
 */

export const DICE = [4, 6, 8, 10, 12, 20, 100];

const MAX_DICE = 100;
const MAX_FACES = 1000;

function rollDie(faces) {
  return 1 + Math.floor(Math.random() * faces);
}

/**
 * Aceita "2d6+3", "d20", "1d8-1" ou um número puro.
 * @returns {{ok: true, total: number, rolls: number[], faces: number, count: number, modifier: number, text: string}
 *          | {ok: false, error: string}}
 */
export function roll(expression) {
  const raw = String(expression ?? "").trim().toLowerCase().replace(/\s+/g, "");
  if (!raw) return { ok: false, error: "expressão vazia" };

  if (/^[+-]?\d+$/.test(raw)) {
    const value = Number(raw);
    return { ok: true, total: value, rolls: [], faces: 0, count: 0, modifier: value, text: String(value) };
  }

  const match = raw.match(/^(\d*)d(\d+)([+-]\d+)?$/);
  if (!match) return { ok: false, error: `não entendi "${expression}"` };

  const count = match[1] ? Number(match[1]) : 1;
  const faces = Number(match[2]);
  const modifier = match[3] ? Number(match[3]) : 0;

  if (count < 1 || count > MAX_DICE) return { ok: false, error: `use de 1 a ${MAX_DICE} dados` };
  if (faces < 2 || faces > MAX_FACES) return { ok: false, error: `face inválida (2–${MAX_FACES})` };

  const rolls = Array.from({ length: count }, () => rollDie(faces));
  const total = rolls.reduce((sum, value) => sum + value, 0) + modifier;

  const parts = [`${count}d${faces}`];
  if (modifier) parts.push(`${modifier > 0 ? "+" : ""}${modifier}`);

  return {
    ok: true,
    total,
    rolls,
    faces,
    count,
    modifier,
    text: `${parts.join(" ")} → [${rolls.join(", ")}]${modifier ? ` ${modifier > 0 ? "+" : ""}${modifier}` : ""} = ${total}`,
  };
}
