import { describe, expect, it } from "vitest";
import {
  announcement,
  diceBreakdown,
  formatTime,
  primaryValue,
  summary,
} from "./dice-format.js";

const roll = {
  id: 1,
  formula: "4d6kh3",
  counters: { total: 16 },
  outcomes: {},
  summary: "4d6kh3 → 16",
  dice: [
    { die: "d6", index: 3, face: 5, dropped_by: null },
    { die: "d6", index: 1, face: 4, dropped_by: null },
    { die: "d6", index: 2, face: 1, dropped_by: "kh" },
    { die: "d6", index: 5, face: 6, dropped_by: null },
  ],
};

describe("summary", () => {
  it("deriva o resumo do record", () => {
    expect(summary(roll)).toBe("4d6kh3 → 16");
  });

  it("inclui outcomes quando existem", () => {
    expect(
      summary({
        formula: "2d6+1 pbta",
        counters: { total: 7 },
        outcomes: { "pbta.tier": "weak hit" },
      }),
    ).toBe("2d6+1 pbta → 7 (pbta.tier: weak hit)");
  });

  it("usa contadores sem total", () => {
    expect(
      summary({ formula: "8d10 cofd", counters: { successes: 2 }, outcomes: {} }),
    ).toBe("8d10 cofd → successes=2");
  });

  it("cai para o summary do envelope quando não há fórmula", () => {
    expect(summary({ summary: "1d6 → 3" })).toBe("1d6 → 3");
    expect(summary(null)).toBe("");
  });
});

describe("diceBreakdown", () => {
  it("agrupa por tipo e marca descartados", () => {
    const groups = diceBreakdown(roll);
    expect(groups).toHaveLength(1);
    expect(groups[0].die).toBe("d6");
    expect(groups[0].dice.map((die) => die.face)).toEqual([5, 4, 1, 6]);
    expect(groups[0].dice.map((die) => die.dropped)).toEqual([false, false, true, false]);
    expect(groups[0].dice[2].dropped_by).toBe("kh");
  });

  it("preserva a ordem de aparição dos tipos", () => {
    const groups = diceBreakdown({
      dice: [
        { die: "d20", index: 19, face: 20, dropped_by: null },
        { die: "d6", index: 2, face: 3, dropped_by: null },
        { die: "d20", index: 0, face: 1, dropped_by: null },
      ],
    });
    expect(groups.map((group) => group.die)).toEqual(["d20", "d6"]);
    expect(groups[0].dice).toHaveLength(2);
  });

  it("lida com envelope sem dados", () => {
    expect(diceBreakdown({})).toEqual([]);
    expect(diceBreakdown(null)).toEqual([]);
  });
});

describe("formatTime", () => {
  it("formata HH:MM com zero à esquerda", () => {
    expect(formatTime(new Date(2026, 11, 21, 9, 5))).toBe("09:05");
    expect(formatTime(new Date(2026, 11, 21, 14, 32))).toBe("14:32");
  });

  it("aceita string ISO e devolve vazio para inválido", () => {
    const date = new Date(2026, 11, 21, 14, 32);
    expect(formatTime(date.toISOString())).toBe("14:32");
    expect(formatTime("")).toBe("");
    expect(formatTime("não é data")).toBe("");
    expect(formatTime(null)).toBe("");
  });
});

describe("announcement e primaryValue", () => {
  it("monta o texto do aria-live", () => {
    expect(announcement({ formula: "2d6+1", counters: { total: 8 } })).toBe(
      "2d6+1, total 8",
    );
    expect(
      announcement({
        formula: "2d6+1 pbta",
        counters: { total: 7 },
        outcomes: { "pbta.tier": "weak hit" },
      }),
    ).toBe("2d6+1 pbta, total 7, pbta.tier weak hit");
  });

  it("extrai o valor principal", () => {
    expect(primaryValue(roll)).toBe("16");
    expect(primaryValue({ counters: { successes: 3 } })).toBe("successes=3");
    expect(primaryValue({})).toBe("—");
  });
});
