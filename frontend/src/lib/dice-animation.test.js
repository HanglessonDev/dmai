import { describe, expect, it } from "vitest";
import {
  LAND_MS,
  MAX_STAGGER_STEPS,
  ROLL_MS,
  STAGGER_MS,
  THROW_MS,
  TUMBLE_MS,
  coprimeStrides,
  parseSides,
  rollFrames,
  rollPlan,
} from "./dice-animation.js";

const ALL_DICE = [2, 4, 6, 8, 10, 12, 20, 100];

describe("parseSides", () => {
  it("lê os lados de dN", () => {
    expect(parseSides("d6")).toBe(6);
    expect(parseSides("d20")).toBe(20);
    expect(parseSides("1d100")).toBe(100);
    expect(parseSides("d4")).toBe(4);
  });

  it("cai para 6 quando ausente ou inválido", () => {
    expect(parseSides(null)).toBe(6);
    expect(parseSides("")).toBe(6);
    expect(parseSides("d1")).toBe(6);
    expect(parseSides("plain")).toBe(6);
  });
});

describe("coprimeStrides", () => {
  it("lista passos coprimos com os lados", () => {
    expect(coprimeStrides(6)).toEqual([1, 5]);
    expect(coprimeStrides(4)).toEqual([1, 3]);
    expect(coprimeStrides(20)).toEqual([1, 3, 7, 9, 11, 13, 17, 19]);
  });
});

describe("rollFrames", () => {
  it("termina sempre na face do record e nunca a mostra antes", () => {
    for (const sides of ALL_DICE) {
      for (let face = 1; face <= sides; face += 1) {
        for (let index = 0; index < 8; index += 1) {
          const frames = rollFrames(face, sides, 5, index);
          expect(frames).toHaveLength(6);
          expect(frames.at(-1)).toBe(face);
          expect(frames.slice(0, -1)).not.toContain(face);
          for (const value of frames) {
            expect(value).toBeGreaterThanOrEqual(1);
            expect(value).toBeLessThanOrEqual(sides);
          }
        }
      }
    }
  });

  it("é determinística: mesma entrada, mesma sequência", () => {
    expect(rollFrames(17, 20, 5, 3)).toEqual(rollFrames(17, 20, 5, 3));
  });

  it("varia a sequência conforme o índice", () => {
    expect(rollFrames(17, 20, 5, 0)).not.toEqual(rollFrames(17, 20, 5, 1));
  });

  it("com zero passos mostra direto a face final", () => {
    expect(rollFrames(4, 6, 0)).toEqual([4]);
  });

  it("clampa faces fora do intervalo", () => {
    expect(rollFrames(0, 6).at(-1)).toBe(1);
    expect(rollFrames(99, 6).at(-1)).toBe(6);
  });

  it("passa por todas as outras faces em d4/d6 com passos suficientes", () => {
    const seen = new Set(rollFrames(3, 6, 5, 0).slice(0, -1));
    expect(seen.size).toBe(5);
    const seenD4 = new Set(rollFrames(2, 4, 6, 0).slice(0, -1));
    expect([...seenD4].sort()).toEqual([1, 3, 4]);
  });
});

describe("rollPlan", () => {
  it("espalha a troca de faces até o pouso", () => {
    const plan = rollPlan(17, 20, 0);
    expect(plan.frames).toHaveLength(6);
    expect(plan.stepMs).toBeGreaterThan(0);
    expect(plan.stepMs * plan.frames.length).toBeLessThanOrEqual(THROW_MS + TUMBLE_MS + 40);
    expect(plan.duration).toBe(ROLL_MS);
    expect(ROLL_MS).toBe(THROW_MS + TUMBLE_MS + LAND_MS);
  });

  it("gira um número inteiro de voltas (pousa em 0°)", () => {
    for (let index = 0; index < 10; index += 1) {
      const plan = rollPlan(6, 6, index);
      expect(Math.abs(plan.spinDeg % 360)).toBe(0);
      expect(Math.abs(plan.spinDeg)).toBeGreaterThanOrEqual(720);
    }
  });

  it("não vaza face entre dados vizinhos: cada plano termina na própria face", () => {
    const first = rollPlan(3, 8, 0);
    const second = rollPlan(6, 8, 1);
    expect(first.frames.at(-1)).toBe(3);
    expect(second.frames.at(-1)).toBe(6);
    expect(first.frames.slice(0, -1)).not.toContain(3);
    expect(second.frames.slice(0, -1)).not.toContain(6);
    expect(first.frames).not.toEqual(second.frames);
    // o plano de um dado depende só da própria face e do índice
    expect(rollPlan(3, 8, 0)).toEqual(first);
  });

  it("escalona o início e limita o atraso em rolagens grandes", () => {
    expect(rollPlan(1, 6, 0).delay).toBe(0);
    expect(rollPlan(1, 6, 2).delay).toBe(2 * STAGGER_MS);
    expect(rollPlan(1, 6, 100).delay).toBe(MAX_STAGGER_STEPS * STAGGER_MS);
    expect(rollPlan(1, 6, 3).totalMs).toBe(3 * STAGGER_MS + ROLL_MS);
  });
});
