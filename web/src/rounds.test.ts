import { describe, expect, it } from "vitest";
import { against, buyName, evenRound, expected, parts, read, sentence, surprises } from "./rounds";
import type { BoardRound } from "./types";

const row = (n: number, chance: number, won: number, over: Partial<{ att: number; gear: number; foe: number; pistol: number }> = {}): BoardRound =>
  [n, over.att ?? 1, over.gear ?? 23400, over.foe ?? 9850, 3, 1, chance, won, over.pistol ?? 0];

describe("round board", () => {
  it("names a buy from the equipment value alone", () => {
    expect([9999, 10000, 19999, 20000].map(buyName)).toEqual(["eco", "light buy", "light buy", "full buy"]);
  });
  it("reads one round out in full", () => {
    expect(sentence(read(row(7, 0.84, 0)))).toBe(
      "Round 7, attacking. Equipment 23.4k (full buy) against 9.8k (eco). Ultimates ready: 3 against 1. Win chance 84%, lost.");
    expect(sentence(read(row(1, 0.5, 1, { gear: 4000, foe: 4000, pistol: 1 })))).toContain("Pistol round, equipment 4.0k against 4.0k");
  });
  it("picks out rounds that went clearly against the chance, the most surprising first", () => {
    const rounds = [row(2, 0.7, 0), row(3, 0.1, 1), row(4, 0.9, 1), row(5, 0.6, 0), row(6, 0.35, 1), row(8, 0.65, 0)].map(read);
    expect(rounds.map(against)).toEqual([true, true, false, false, true, true]);
    expect(surprises(rounds).map((r) => r.n)).toEqual([3, 2, 6, 8]);
    expect(surprises(rounds, 1)).toHaveLength(1);
  });
  it("adds the chances up", () => expect(expected([row(1, 0.25, 1), row(2, 0.5, 0)].map(read))).toBe(0.75));
  it("turns a rating gap into an even-equipment chance", () => {
    expect(evenRound(0, 1)).toBe(0.5);
    expect(evenRound(400, 1)).toBeCloseTo(0.731, 3);
    expect(evenRound(-400, 1) + evenRound(400, 1)).toBeCloseTo(1);
  });
  it("splits the header at half time and at overtime", () => {
    const n = [...Array(26).keys()].map((i) => row(i + 1, 0.5, 1, { att: i < 12 || i === 25 ? 1 : 0 }));
    expect(parts(n.map(read))).toEqual([["Attacking", 12], ["Defending", 12], ["Overtime", 2]]);
  });
});
