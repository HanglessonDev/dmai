/**
 * Animação determinística 2D dos dados (spec 0001, F4).
 *
 * Nada aqui sorteia: as faces finais vêm do record do servidor e todos os
 * quadros intermediários são derivados de (face final, lados, índice).
 * A animação é decorativa; o texto do RollFeed continua sendo a fonte de verdade.
 */

export const THROW_MS = 120;
export const TUMBLE_MS = 260;
export const LAND_MS = 140;
export const ROLL_MS = THROW_MS + TUMBLE_MS + LAND_MS;
export const STAGGER_MS = 32;
export const MAX_STAGGER_STEPS = 14;
export const TUMBLE_STEPS = 5;

/** Extrai o número de lados de "d20" / "1d6" / "d100"; padrão 6. */
export function parseSides(die) {
  const match = String(die ?? "").match(/d(\d+)/i);
  const sides = match ? Number.parseInt(match[1], 10) : 6;
  return Number.isFinite(sides) && sides >= 2 ? sides : 6;
}

function gcd(a, b) {
  let x = a;
  let y = b;
  while (y) {
    [x, y] = [y, x % y];
  }
  return x;
}

/** Passos coprimos com `sides` (ciclam por todas as faces sem repetir). */
export function coprimeStrides(sides) {
  const total = Math.max(2, Math.trunc(Number(sides) || 6));
  const strides = [];
  for (let step = 1; step < total; step += 1) {
    if (gcd(step, total) === 1) strides.push(step);
  }
  return strides;
}

function normalizeFace(face, sides) {
  const value = Math.trunc(Number(face));
  if (!Number.isFinite(value)) return 1;
  return Math.min(sides, Math.max(1, value));
}

/**
 * Sequência de faces exibidas durante a rolagem.
 * O último elemento é SEMPRE `face` (valor do record); nenhum quadro
 * intermediário mostra a face final. Determinística por (face, sides, index).
 *
 * @param {number} face - face final (1..sides)
 * @param {number} sides - número de lados (2+)
 * @param {number} [steps=5] - quantos quadros intermediários
 * @param {number} [index=0] - índice do dado (varia o passo sem RNG)
 * @returns {number[]} `steps + 1` faces, a última igual a `face`
 */
export function rollFrames(face, sides, steps = TUMBLE_STEPS, index = 0) {
  const total = Math.max(2, Math.trunc(Number(sides) || 6));
  const finalFace = normalizeFace(face, total);
  const count = Math.max(0, Math.trunc(Number(steps) || 0));
  if (count === 0) return [finalFace];

  const strides = coprimeStrides(total);
  const stride = strides[((index % strides.length) + strides.length) % strides.length];
  const frames = [];
  for (let j = 0; j < count; j += 1) {
    // multiplicador em 1..(total-1): com passo coprimo nunca cai na face final
    const multiplier = ((count - j - 1) % (total - 1)) + 1;
    frames.push(((finalFace - 1 + stride * multiplier) % total) + 1);
  }
  frames.push(finalFace);
  return frames;
}

/**
 * Plano de animação de um dado: quadros, tempos e parâmetros de movimento.
 * Tudo derivado de (face, sides, index) — mesma rolagem, mesma animação.
 */
export function rollPlan(face, sides, index = 0) {
  const total = Math.max(2, Math.trunc(Number(sides) || 6));
  const finalFace = normalizeFace(face, total);
  const frames = rollFrames(finalFace, total, TUMBLE_STEPS, index);
  const stepMs = Math.round((THROW_MS + TUMBLE_MS) / frames.length);
  const turns = 2 + (((index % 3) + 3) % 3);
  const direction = index % 2 === 0 ? 1 : -1;
  const spinDeg = direction * turns * 360;
  const startDeg = [-24, 18, -12, 30, -18, 10][((index % 6) + 6) % 6];
  const driftPx = [6, -5, 4, -7, 3, -4][((index % 6) + 6) % 6];
  const delay = Math.min(index, MAX_STAGGER_STEPS) * STAGGER_MS;
  return {
    face: finalFace,
    sides: total,
    frames,
    stepMs,
    delay,
    duration: ROLL_MS,
    totalMs: delay + ROLL_MS,
    spinDeg,
    startDeg,
    driftPx,
  };
}
