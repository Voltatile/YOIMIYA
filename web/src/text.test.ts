import { describe, expect, it } from "vitest";
import { spread } from "./Plan";
import { brief, byCircuit, clock, nice, readHash, writeHash } from "./text";
import type { Slice, Team } from "./types";

const rate = { k: 6, n: 10, lo: 0.4, hi: 0.8 };
const team = { name: "Test Five", roster: ["a", "b", "c", "d", "e"] } as Team;
const slice = {
  side: "defender", rounds: 40, maps: 4, from: "2026-01-01", to: "2026-02-01", cards: [],
  entry: { won: rate, traded: rate, convert: rate, expected: null },
} as unknown as Slice;

describe("text", () => {
  it("counts the round clock down from 1:40", () => {
    expect([0, 20, 95, 130].map(clock)).toEqual(["1:40", "1:20", "0:05", "0:00"]);
  });
  it("rounds half seconds like the Python card clock and clamps at zero", () => {
    const times = [-0.5, 0, 20, 39.5, 40.499, 40.5, 40.501, 41.5, 98.5, 99.499, 99.5, 99.501, 100, 100.5, 130];
    expect(times.map(clock)).toEqual([
      "1:41", "1:40", "1:20", "1:01", "1:00", "1:00", "0:59", "0:59", "0:02", "0:01", "0:01", "0:00", "0:00", "0:00", "0:00",
    ]);
  });
  it("reads only well-formed links", () => {
    expect(readHash("#79-lotus-defender")).toEqual({ team: "79", map: "lotus", side: "defender" });
    expect(readHash("#79-lotus-defender-3429")).toEqual({ team: "79", map: "lotus", side: "defender", own: "3429" });
    for (const link of ["#79-lotus-defender", "#79-lotus-attacker-3429"]) expect(writeHash(readHash(link)!)).toBe(link);
    expect(readHash("#79-lotus-middle")).toBeNull();
    expect(readHash("#../x-lotus-defender")).toBeNull();
  });
  it("round-trips each tab with or without an own team", () => {
    for (const tab of ["plan", "map", "rounds", "stats", "method"] as const) {
      const withoutOwn = { team: "79", map: "lotus", side: "defender" as const, tab };
      const withOwn = { ...withoutOwn, side: "attacker" as const, own: "3429" };
      for (const [view, hash] of [[withoutOwn, `#79-lotus-defender-${tab}`], [withOwn, `#79-lotus-attacker-3429-${tab}`]] as const) {
        expect(writeHash(view)).toBe(hash);
        expect(readHash(hash)).toEqual(view);
      }
    }
  });
  it("ignores unknown tabs while retaining the rest of the link", () => {
    for (const [hash, view] of [
      ["#79-lotus-defender-unknown", { team: "79", map: "lotus", side: "defender" }],
      ["#79-lotus-attacker-3429-unknown", { team: "79", map: "lotus", side: "attacker", own: "3429" }],
    ] as const) {
      const parsed = readHash(hash);
      expect(parsed).toMatchObject(view);
      expect([undefined, "plan"]).toContain(Reflect.get(parsed ?? {}, "tab"));
    }
  });
  it("names agents", () => expect([nice("kay/o"), nice("toxic-screen")]).toEqual(["KAY/O", "Toxic Screen"]));
  it("says so when nothing passed", () => expect(brief(team, "lotus", slice, "scout")).toContain("No habit passed the test"));
  it("changes the advice between scouting and self-check", () => {
    const card = { ...rate, type: "pattern", if: "x", then: "y", do: "DO", own: "OWN", drop: "D", receipts: [] };
    const s = { ...slice, cards: [card] } as unknown as Slice;
    expect(brief(team, "lotus", s, "scout")).toContain("- DO");
    expect(brief(team, "lotus", s, "own")).toContain("- OWN");
  });
  it("labels a brief made from invented matches", () => {
    expect(brief(team, "kilnyard", slice, "scout", true)).toContain("Synthetic demo data");
    expect(brief(team, "lotus", slice, "scout")).not.toContain("Synthetic");
    expect(brief(team, "kilnyard", slice, "scout", true, "# Win plan").indexOf("Synthetic")).toBeLessThan(5);
  });
  it("groups teams by circuit and year, newest first", () => {
    const teams = [{ event: "VALORANT Masters - Masters Toronto", last: "2025-06-22" }, { event: "Game Changers NA - Split 1 2026", last: "2026-05-01" }, { event: "VCT Americas", last: "2025-08-01" }];
    expect(byCircuit(teams).map(([g, t]) => [g, t.length])).toEqual([["Game Changers 2026", 1], ["VCT 2025", 2]]);
  });
  it("separates markers that sit on one spot", () => {
    const [a, b] = spread([{ x: 5, y: 5 }, { x: 5, y: 5 }], 4);
    expect(Math.hypot(a![0] - b![0], a![1] - b![1])).toBeGreaterThan(3.9);
  });
});
