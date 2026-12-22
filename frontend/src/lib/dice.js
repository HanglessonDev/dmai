/**
 * Validação consultiva da expressão (só UX).
 * NÃO sorteia nada: o resultado sempre vem do servidor
 * (`dice.roll` → `dice.result`; spec 0001).
 */

export const DICE = [4, 6, 8, 10, 12, 20, 100];

export const MAX_EXPRESSION_LENGTH = 200;
export const MAX_DICE = 100;
export const MAX_FACES = 1000;
export const MAX_TERMS = 20;

/**
 * Checagem local e permissiva (espelha as guardas do servidor).
 * Nunca devolve resultado de rolagem.
 * @returns {{ok: true, expr: string} | {ok: false, error: string}}
 */
export function validateExpression(expression) {
  const expr = String(expression ?? "").trim();
  if (!expr) return { ok: false, error: "expressão vazia" };
  if (expr.length > MAX_EXPRESSION_LENGTH) {
    return { ok: false, error: `expressão com mais de ${MAX_EXPRESSION_LENGTH} caracteres` };
  }

  for (const match of expr.matchAll(/(\d*)d(\d+)/gi)) {
    const count = match[1] ? Number(match[1]) : 1;
    const faces = Number(match[2]);
    if (count > MAX_DICE) {
      return { ok: false, error: `use no máximo ${MAX_DICE} dados` };
    }
    if (faces < 1 || faces > MAX_FACES) {
      return { ok: false, error: `face inválida (1–${MAX_FACES})` };
    }
  }

  const terms = (expr.match(/[+-]/g) ?? []).length;
  if (terms > MAX_TERMS) {
    return { ok: false, error: `use no máximo ${MAX_TERMS} termos` };
  }

  return { ok: true, expr };
}
