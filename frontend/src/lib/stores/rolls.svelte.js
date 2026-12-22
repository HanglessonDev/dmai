import { announcement } from "../dice-format.js";

const MAX_ITEMS = 200;

/** Estado compartilhado do feed (Svelte 5 runes). */
export const rolls = $state({
  items: [],
  latest: null,
  announcement: "",
});

function sortNewestFirst(items) {
  return [...items].sort((a, b) => Number(b?.id ?? 0) - Number(a?.id ?? 0));
}

/**
 * Aplica uma mensagem `dice.result` (envelope direto ou `{ roll }`)
 * ao feed, sem duplicar ids.
 */
export function applyResult(payload) {
  const roll = payload?.roll ?? payload;
  if (!roll || typeof roll !== "object" || roll.id == null) return;
  const id = Number(roll.id);
  const existing = rolls.items.find((item) => Number(item.id) === id);
  if (!existing) {
    rolls.items = sortNewestFirst([roll, ...rolls.items]).slice(0, MAX_ITEMS);
  }
  const current = existing ?? roll;
  if (!rolls.latest || id >= Number(rolls.latest.id ?? 0)) {
    rolls.latest = current;
    rolls.announcement = announcement(current);
  }
}

/** Substitui o histórico pelo retorno de `GET /rolls` (reconexão). */
export function replaceHistory(items) {
  if (!Array.isArray(items)) return;
  rolls.items = sortNewestFirst(
    items.filter((item) => item && typeof item === "object" && item.id != null),
  ).slice(0, MAX_ITEMS);
  if (!rolls.latest && rolls.items.length) {
    rolls.latest = rolls.items[0];
    rolls.announcement = announcement(rolls.items[0]);
  }
}

export function resetRolls() {
  rolls.items = [];
  rolls.latest = null;
  rolls.announcement = "";
}
