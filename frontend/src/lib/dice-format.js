/**
 * Funções puras de formatação/exibição de rolagens.
 * Não sorteiam nada: os valores vêm sempre do envelope do servidor.
 */

function counterValue(counters) {
  if (!counters || typeof counters !== "object") return null;
  if ("total" in counters) return String(counters.total);
  const entries = Object.entries(counters);
  if (!entries.length) return null;
  return entries.map(([name, value]) => `${name}=${value}`).join(", ");
}

/**
 * Resumo textual da rolagem, derivado do record:
 * "4d6kh3 → 16" ou "2d6+1 pbta → 7 (pbta.tier: weak hit)".
 * @param {Record<string, any> | null | undefined} roll
 */
export function summary(roll) {
  if (!roll || typeof roll !== "object") return "";
  const formula = roll.formula ?? roll.record?.formula ?? "";
  if (!formula) return typeof roll.summary === "string" ? roll.summary : "";
  const counters = roll.counters ?? roll.record?.result?.counters;
  const value = counterValue(counters) ?? "—";
  let text = `${formula} → ${value}`;
  const outcomes = roll.outcomes ?? roll.record?.result?.outcomes ?? {};
  const parts = Object.entries(outcomes).map(([name, outcome]) => `${name}: ${outcome}`);
  if (parts.length) text += ` (${parts.join(", ")})`;
  return text;
}

/** Valor principal (total ou contadores) para destaque na UI. */
export function primaryValue(roll) {
  const counters = roll?.counters ?? roll?.record?.result?.counters;
  return counterValue(counters) ?? "—";
}

/**
 * Agrupa os dados por tipo (`d6`, `d20`...) preservando a ordem de aparição.
 * Cada dado mantém `index`, `face` e `dropped_by` do record.
 * @param {Record<string, any> | null | undefined} roll
 */
export function diceBreakdown(roll) {
  const dice = Array.isArray(roll?.dice) ? roll.dice : [];
  const groups = [];
  const byDie = new Map();
  for (const die of dice) {
    const name = String(die?.die ?? "d?");
    let group = byDie.get(name);
    if (!group) {
      group = { die: name, dice: [] };
      byDie.set(name, group);
      groups.push(group);
    }
    group.dice.push({
      die: name,
      index: Number(die?.index ?? 0),
      face: Number(die?.face ?? 0),
      dropped_by: die?.dropped_by ?? null,
      dropped: die?.dropped_by != null,
    });
  }
  return groups;
}

/** Formata um instante como HH:MM (hora local); vazio se inválido. */
export function formatTime(value) {
  if (value == null || value === "") return "";
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${hours}:${minutes}`;
}

/** Texto para a região aria-live: "2d6+1, total 8". */
export function announcement(roll) {
  if (!roll || typeof roll !== "object") return "";
  const formula = roll.formula ?? roll.record?.formula ?? "";
  const counters = roll.counters ?? roll.record?.result?.counters ?? {};
  const outcomeEntries = Object.entries(roll.outcomes ?? roll.record?.result?.outcomes ?? {});
  const parts = Object.entries(counters).map(([name, value]) =>
    name === "total" ? `total ${value}` : `${name} ${value}`,
  );
  const outcomeParts = outcomeEntries.map(([name, outcome]) => `${name} ${outcome}`);
  return [formula, ...parts, ...outcomeParts].filter(Boolean).join(", ");
}
