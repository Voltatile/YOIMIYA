import { beforeAll, describe, expect, it, vi } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

const state = vi.hoisted(() => ({ values: [] as unknown[], next: 0 }));
vi.mock("react", async (original) => {
  const react = await original<typeof import("react")>();
  return { ...react, useState: (initial: unknown) => react.useState(state.next < state.values.length ? state.values[state.next++] : initial) };
});
vi.mock("./Board", () => ({ Board: () => null }));
vi.mock("./Charts", () => ({ ClockChart: () => null, Meter: () => null }));
vi.mock("./Method", () => ({ MethodBand: () => null }));
vi.mock("./Plan", () => ({ Plan: () => null }));
vi.mock("./WinPlan", () => ({ WinPlan: () => null }));

let App: typeof import("./App").App;
let revealPickedMarker: typeof import("./App").revealPickedMarker;
beforeAll(async () => {
  vi.stubGlobal("window", { self: 0, top: 0 });
  ({ App, revealPickedMarker } = await import("./App"));
});

const rate = { k: 1, n: 1, lo: 0, hi: 1 };
const slice = {
  rounds: 1, maps: 1, from: "2026-01-01", to: "2026-01-01", won: rate,
  patterns: [], cards: [], agents: [], plants: {},
  entry: { points: [], won: rate, traded: rate, expected: null, convert: rate, supported: rate, first: [], nearest: 0 },
  operator: { start: rate, holders: [], win_with: rate, win_without: rate, kill_spots: [] }, clock: [], league_clock: [],
};
const ref = { id: "1", name: "Test Five", event: "VCT", last: "2026-01-01", maps: { lotus: 1 } };
const team = { ...ref, roster: [], maps: { lotus: { defender: slice } }, boards: { lotus: [] } };
const index = { teams: [ref], method: { league: { defender: {}, attacker: {} }, board: { model: {} } }, synthetic: false };

function render(side: "attacker" | "defender", tab: "map" | "stats") {
  state.values = [index, { lotus: {} }, {}, team, { team: "1", map: "lotus", side, tab }, "scout", "setup", null, "", "", 0, 0, null];
  state.next = 0;
  return renderToStaticMarkup(createElement(App));
}

describe("missing side data", () => {
  for (const tab of ["map", "stats"] as const) {
    it(`keeps navigation and the side picker on ${tab}`, () => {
      const html = render("attacker", tab);
      expect(html).not.toContain("Loading the floor plans");
      expect(html).toContain("YOIMIYA");
      expect(html).toContain("Opponent");
      const start = html.indexOf(tab === "map" ? 'class="panel print workspace"' : 'class="panel stats"');
      const panel = html.slice(start, html.indexOf('<div class="panel', start));
      expect(panel).not.toMatch(/^class="[^"]*" hidden/);
      expect(panel).toContain("No attacking rounds of Test Five on Lotus");
      expect(panel).toContain("Defending</button>");
    });
  }
  for (const tab of ["map", "stats"] as const)
    it(`renders the available side on ${tab}`, () => {
      const html = render("defender", tab);
      expect(html).not.toContain("Loading the floor plans");
      expect(html).toContain("Agents played");
      expect(html).not.toContain("No defending rounds of Test Five on Lotus");
    });
});

describe("revealing a picked marker", () => {
  it("scrolls the picked circle on a narrow phone, but not on desktop", () => {
    const scrollIntoView = vi.fn();
    const querySelector = vi.fn(() => ({ scrollIntoView }));
    const region = { querySelector } as unknown as HTMLDivElement;
    const media = vi.fn(() => ({ matches: true }));
    vi.stubGlobal("matchMedia", media);
    revealPickedMarker(region);
    expect(media).toHaveBeenCalledWith("(max-width: 600px)");
    expect(querySelector).toHaveBeenCalledWith(".mark.picked circle");
    expect(scrollIntoView).toHaveBeenCalledWith({ block: "nearest", inline: "center" });
    media.mockReturnValue({ matches: false });
    revealPickedMarker(region);
    expect(scrollIntoView).toHaveBeenCalledTimes(1);
    media.mockReturnValue({ matches: true });
    expect(() => revealPickedMarker(null)).not.toThrow();
  });
});