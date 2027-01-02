import { describe, expect, it } from "vitest";
import type { Beside, Card, Habit, Method, TeamPlan, TeamRef } from "./types";
import { habitText, ownTeam, planText, proofs, readyFor, standing, verdict } from "./planRules";

const beside = (k: number, n: number, lo: number, hi: number, rate = 0.15, kind: "equal" | "all" = "equal"): Beside =>
  ({ k, n, lo, hi, maps: 9, peers: { kind, teams: 8, rate } });
const team = (id: string, event = "VCT Americas") => ({ id, name: `T${id}`, event, last: "2025-08-01" }) as TeamRef;
const habit = (name: Habit["habit"], away: number): Habit => ({ habit: name, value: 0.6, usual: 0.3, n: 70, maps: 10, away });
const card = (ability: string, lo: number, over: Partial<Card> = {}) => ({
  type: "pattern", agent: "omen", ability, phase: "setup", then: `expect ${ability} placed from near A Main`, do: "DO", k: 9, n: 10, lo, hi: 1, ...over }) as Card;
const plan: TeamPlan = { when: "VCT 2025", down: beside(8, 87, 0.03, 0.17), up: beside(20, 40, 0.35, 0.65, 0.2), force: beside(3, 6, 0.1, 0.9), habits: [habit("op_defence", 2), habit("plant", -1.5), habit("force", 1.1)] };
const held = { n: 100, r: 0.5, clear: 100, held: 75 };
const method = { backtest: { passed: { n: 100, held: 86 } }, plan: { habits: { op_attack: held, plant: { ...held, held: 65 } } } } as unknown as Method;

describe("win plan", () => {
  it("plans for the team asked for, then Cloud9, then a team of the opponent's circuit, never the opponent", () => {
    const all = [team("5"), team("79"), team("3429"), team("8")];
    expect(ownTeam(all, "5", "8")?.id).toBe("8");
    expect(ownTeam(all, "5")?.id).toBe("79");
    expect(ownTeam(all, "79", "79")?.id).toBe("3429");
    expect(ownTeam([team("1", "GC"), team("2"), team("3")], "3")?.id).toBe("2");
    expect(ownTeam([team("1")], "1")).toBeUndefined();
  });
  it("calls a difference only when it is clear of chance", () => {
    expect([plan.down, plan.up, plan.force, beside(1, 60, 0, 0.09)].map(standing)).toEqual(["same", "more", "few", "less"]);
    expect(standing({ ...plan.up, peers: null })).toBe("few");
  });
  it("puts the standing into words", () => {
    expect(verdict(plan.up, "move")).toBe("You already do this more than teams of your strength. Keep it.");
    expect(verdict(beside(20, 40, 0.35, 0.65, 0.2, "all"), "force")).toBe("You force more than other teams.");
    expect(verdict(plan.force, "move")).toBe("Only 6 such rounds, too few to compare.");
    expect(verdict(beside(0, 0, 0, 1), "move")).toBe("No such rounds yet.");
  });
  it("words a habit by its direction", () => {
    expect(habitText(habit("op_defence", 2)).title).toBe("Often an Operator on defence");
    expect(habitText(habit("op_defence", -2)).title).toBe("Rarely an Operator on defence");
    expect(habitText({ ...habit("plant", 1), value: 55, usual: 45 }).fact).toBe("With 0:45 on the clock on average. Usual is 0:55. Last 10 maps.");
  });
  it("takes two team habits and one utility spot a side, and Viper's screen only when nothing else passed", () => {
    const ready = readyFor(plan, { defender: { cards: [card("toxic-screen", 0.9), card("trapwire", 0.5)] }, attacker: { cards: [card("toxic-screen", 0.9), card("x", 0.5, { type: "operator" })] } });
    expect(ready.map((r) => r.title)).toEqual(["Often an Operator on defence", "Early plants", "Omen Trapwire before the round, defending", "Omen Toxic Screen before the round, attacking"]);
    expect(ready[2]!.fact).toBe("Trapwire placed from near A Main: 9 of 10 rounds with Omen that reached this phase before the plant or round end.");
    expect(readyFor(undefined, {})).toEqual([]);
  });
  it("writes the plan out with its evidence and no promised gain", () => {
    const text = planText("Us", "Them", "lotus", plan, readyFor(plan, {}), method);
    expect(text).toContain("# Win plan: Us against Them, Lotus");
    expect(text).toContain("You lost the first player (4v5): 8 of 87, teams of your strength 15%. You do this about as often as teams of your strength. Medium evidence.");
    expect(text).toContain("Habit repeats, gain not proven. Team habits this clear were still on the same side of usual over the next three maps 70% of the time, utility spots 86%.");
    expect(text).toContain("Neutral.");
    expect(planText("Us", "Them", "lotus", plan, [], method)).toContain("No habit stands out");
  });
  it("ranks its own proof", () => expect(Object.values(proofs(method)).map((p) => p.level)).toEqual(["medium", "weak", "repeats", "neutral"]));
});
