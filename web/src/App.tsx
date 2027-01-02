import { useEffect, useMemo, useRef, useState } from "react";
import { Board } from "./Board";
import { ClockChart, Meter } from "./Charts";
import { MethodBand } from "./Method";
import { Plan } from "./Plan";
import { brief, byCircuit, clock, type Mode, nice, pct, PHASES, readHash, sideWord, type Tab, TABS, type View, writeHash } from "./text";
import type { Card, FloorPlan, Index, Pattern, Phase, Receipt, Side, Team, TeamPlan } from "./types";
import { WinPlan } from "./WinPlan";
import { ownTeam, planText, readyFor } from "./planRules";


const get = async <T,>(path: string): Promise<T> => {
  const res = await fetch(`./data/${path}`);
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
};

const START: View = { team: "96", map: "lotus", side: "defender" };  // G2 Esports, a rival of Cloud9
const canPrint = window.self === window.top;

export function revealPickedMarker(region: HTMLDivElement | null) {
  if (matchMedia("(max-width: 600px)").matches)
    region?.querySelector(".mark.picked circle")?.scrollIntoView({ block: "nearest", inline: "center" });
}

export function App() {
  const [index, setIndex] = useState<Index | null>(null);
  const [plans, setPlans] = useState<Record<string, FloorPlan> | null>(null);
  const [winPlans, setWinPlans] = useState<Record<string, TeamPlan> | null>(null);
  const [team, setTeam] = useState<Team | null>(null);
  const [view, setView] = useState<View>(() => readHash(location.hash) ?? START);
  const [mode, setMode] = useState<Mode>("scout");
  const [layer, setLayer] = useState<Phase | "duels">("setup");
  const [picked, setPicked] = useState<Pattern | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const tab = view.tab ?? "plan";
  const mapTitle = useRef<HTMLHeadingElement>(null);
  const mapScroll = useRef<HTMLDivElement>(null);
  const [toMap, setToMap] = useState(0);
  useEffect(() => { if (toMap) mapTitle.current?.focus({ preventScroll: true }); }, [toMap]);
  const [showMarker, setShowMarker] = useState(0);
  useEffect(() => { if (showMarker) revealPickedMarker(mapScroll.current); }, [showMarker]);

  useEffect(() => {
    Promise.all([get<Index>("index.json"), get<Record<string, FloorPlan>>("maps.json"), get<Record<string, TeamPlan>>("plans.json")])
      .then(([i, p, w]) => { setIndex(i); setPlans(p); setWinPlans(w); }).catch((e) => setError(String(e)));
    const onHash = () => { const v = readHash(location.hash); if (v) setView(v); };
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  const ref = index?.teams.find((t) => t.id === view.team) ?? index?.teams[0];
  useEffect(() => {
    if (!ref) return;
    let live = true;
    get<Team>(`teams/${ref.id}.json`).then((t) => live && setTeam(t)).catch((e) => setError(String(e)));
    return () => { live = false; };
  }, [ref]);

  // "Check ourselves" reads your own team's file, not the opponent's
  const [ownData, setOwnData] = useState<Team | null>(null);
  const ownId = index && ref ? ownTeam(index.teams, ref.id, view.own)?.id : undefined;
  useEffect(() => {
    if (!ownId) return;
    let live = true;
    get<Team>(`teams/${ownId}.json`).then((t) => live && setOwnData(t)).catch((e) => setError(String(e)));
    return () => { live = false; };
  }, [ownId]);

  const go = (next: Partial<View>, clear = true) => {
    const v = { ...view, team: ref?.id ?? view.team, map, ...next };
    const maps = index?.teams.find((t) => t.id === v.team)?.maps ?? {};
    if (!(v.map in maps)) v.map = Object.keys(maps).sort((a, b) => maps[b]! - maps[a]!)[0] ?? v.map;
    setView(v); if (clear) { setPicked(null); setNote(""); }
    history.replaceState(null, "", writeHash(v));
  };

  const ready = team && team.id === ref?.id ? team : null;
  const map = ready && !(view.map in ready.maps) ? Object.keys(ready.maps)[0]! : view.map;
  const slice = ready?.maps[map]?.[view.side];
  const shown = useMemo(() => {
    const patterns = layer === "duels" ? [] : (slice?.patterns ?? []).filter((p) => p.phase === layer);
    const first = patterns.slice(0, 9);
    return picked && patterns.includes(picked) && !first.includes(picked) ? [...first.slice(0, 8), picked] : first;
  }, [slice, layer, picked]);

  if (error) return <p className="pad">The data did not load ({error}). The README explains how to build it.</p>;
  if (!index || !plans || !winPlans || !ready) return <p className="pad">Loading the floor plans…</p>;

  const plan = plans[map]!;
  const league = index.method.league[view.side];
  const checks = index.findings ?? index.method;
  const own = ownTeam(index.teams, ready.id, view.own);
  const mine = own && winPlans[own.id];
  const expect = readyFor(winPlans[ready.id], ready.maps[map]!);
  const self = ownData && ownData.id === own?.id ? ownData : null;
  const selfSlice = self?.maps[map]?.[view.side];
  const subject = mode === "scout" ? slice && { team: ready, slice } : self && selfSlice ? { team: self, slice: selfSlice } : null;
  const text = subject ? brief(subject.team, map, subject.slice, mode, index.synthetic, mode === "scout" && mine ? planText(own.name, ready.name, map, mine, expect, checks) : "") : "";
  const copy = () => navigator.clipboard.writeText(text).then(() => setNote("Copied"), () => setNote("Your browser blocked the copy"));
  const show = (c: Card, side: Side = view.side, openMap = false) => {
    if (openMap) go({ side, tab: "map" });
    else if (side !== view.side) go({ side });
    const p = ready.maps[map]?.[side]?.patterns.find((q) => q.phase === c.phase && q.agent === c.agent && q.ability === c.ability && q.x === c.x && q.y === c.y);
    if (p) { setLayer(p.phase); setPicked(p); setShowMarker((n) => n + 1); } else if (c.type === "trade") setLayer("duels");
  };
  const open = (t: Tab) => { go({ tab: t }, false); scrollTo(0, 0); };
  const showOnMap = (c: Card, side: Side) => { show(c, side, true); scrollTo(0, 0); setToMap((n) => n + 1); };
  const sides = <Toggle label="Side" value={view.side} set={(side) => go({ side })} options={[["defender", "Defending"], ["attacker", "Attacking"]]} />;

  return (
    <>
      <header>
        <h1>YOIMIYA</h1>
        <nav className="tabs" aria-label="Sections">
          {TABS.map(([id, label]) => <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => open(id)}>{label}</button>)}
        </nav>
        <div className="pickers">
          {own && <label>Your team<select id="own" value={own.id} onChange={(e) => go({ own: e.target.value })}>
            {byCircuit(index.teams.filter((t) => t.id !== ready.id)).map(([group, list]) => (
              <optgroup key={group} label={group}>{list.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</optgroup>))}</select></label>}
          <span className="vs" aria-hidden="true">VS</span>
          <label>Opponent<select id="team" value={ready.id} onChange={(e) => go({ team: e.target.value })}>
            {byCircuit(index.teams).map(([group, teams]) => (
              <optgroup key={group} label={group}>{teams.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</optgroup>))}</select></label>
          <label>Map<select id="map" value={map} onChange={(e) => go({ map: e.target.value })}>
            {Object.entries(ref!.maps).sort((a, b) => b[1] - a[1]).map(([m, n]) => <option key={m} value={m}>{nice(m)} ({n} maps)</option>)}</select></label>
        </div>
        {index.synthetic && <p className="demo" role="note">Synthetic demo data: teams, players, maps and matches are invented. The analysis is the same code that runs on real matches.</p>}
      </header>

      <main>
      <div className={mode === "scout" ? "panel print" : "panel"} hidden={tab !== "plan"}>
        {own && mine
          ? <WinPlan own={own} foe={ref!} map={map} mine={mine} ready={expect} checks={checks} onShow={showOnMap} />
          : <p className="pad">No win plan for this team yet.</p>}
      </div>

      <div className="panel print workspace" hidden={tab !== "map"}>
        {slice ? <>
        <section className="map"><div className="stick">
          <div className="layers" role="group" aria-label="What the plan shows">
            {PHASES.map((p) => (
              <button key={p.id} aria-pressed={layer === p.id} onClick={() => { setLayer(p.id); setPicked(null); }}>{p.label}</button>
            ))}
            <button aria-pressed={layer === "duels"} onClick={() => { setLayer("duels"); setPicked(null); }}>First duels</button>
          </div>
          <div ref={mapScroll} className="plan-scroll" role="region" aria-label="Scrollable floor plan" tabIndex={0}>
            <Plan plan={plan} patterns={shown} picked={picked} onPick={setPicked} duels={layer === "duels" ? slice.entry.points : null} />
          </div>
          <p className="scroll-hint">Scroll sideways to see the whole floor plan.</p>
          <p className="key">
            {layer === "duels"
              ? "Bigger circles hold more first duels. A cross marks spots where most were lost and not traded."
              : shown.length ? "Filled markers passed the test. Hollow ones are leads only. Markers show where the caster stood and aimed."
                : "No spot was used in 15% of rounds or more in this phase."}
          </p>
        </div></section>

        <aside className="sidebar">
        <section className="spotlist">
          {sides}
          <h2 ref={mapTitle} tabIndex={-1}>{ready.name} {sideWord(view.side)} on {nice(map)}</h2>
          <p className="base">
            {slice.rounds} rounds on {slice.maps} maps, {slice.from} to {slice.to}. Won {pct(slice.won.k / slice.won.n)}.
            Counts only maps where at least four of {ready.roster.join(", ")} played.
            Pattern counts use rounds where the agent played and the phase was reached before the plant or round end.
          </p>
          {layer !== "duels" && shown.length > 0 && <PatternList items={shown} picked={picked} onPick={setPicked} />}
        </section>

        <section className="brief">
          <Toggle label="Purpose" value={mode} set={setMode} options={[["scout", "Scout them"], ["own", "Check ourselves"]]} />
          <h3>{mode === "scout" ? "What to expect" : `What opponents can read in ${own?.name ?? "your team"}`}</h3>
          {!subject && <p>No {sideWord(view.side)} rounds of your team on {nice(map)} yet.</p>}
          {subject?.slice.cards.length === 0 && <p>No habit passed the test on this map and side. Do not plan around one.</p>}
          <ol className="cards">
            {subject?.slice.cards.map((c) => (
              <li key={c.if + c.then}>
                <p><b>If</b> {c.if}, <b>then</b> {c.then}.</p>
                <p className="do">{mode === "scout" ? c.do : c.own}</p>
                <p className="proof">
                  {c.k} of {c.n} {c.type === "trade" ? "lost duels" : c.type === "pattern" ? "rounds with the agent that reached the phase before the plant or round end" : "rounds"}{c.maps ? `, ${c.maps_hit} of ${c.maps} maps` : ""}
                  {c.status === "holds" && ", also seen on the last two maps"}
                  {mode === "scout" && c.type !== "operator" && <button className="link" onClick={() => show(c)}>Show on the map</button>}
                </p>
              </li>
            ))}
          </ol>
          <div className="actions">
            <button className="main" onClick={copy} disabled={!subject}>Copy the brief</button>
            {canPrint && <button onClick={() => print()}>Print</button>}
            <span role="status">{note}</span>
          </div>
        </section>
        </aside>
        </> : <section className="sidebar">
          {sides}
          <h2 ref={mapTitle} tabIndex={-1}>{ready.name} {sideWord(view.side)} on {nice(map)}</h2>
          <p>No {sideWord(view.side)} rounds of {ready.name} on {nice(map)} yet.</p>
        </section>}
      </div>

      <div className="panel print" hidden={tab !== "rounds"}>
        <Board key={`${ready.id}-${map}`} name={ready.name} map={map} matches={ready.boards[map]!}
          per400={index.method.board.model.strength_400!} check={checks.board} />
      </div>

      <div className="panel stats" hidden={tab !== "stats"}>
        <div className="head">
          <h2>{ready.name} {sideWord(view.side)} on {nice(map)}</h2>
          {sides}
        </div>
        {slice ? <>
        <p className="base">The bar is this team. The teal mark is what it is compared with. The thin line is the 95% interval.</p>
        <section className="facts">
          <div>
            <h3>Agents played</h3>
            <p>Player-round records, out of {slice.rounds} team rounds on this map and side. Up to seven agents are shown.</p>
            {slice.agents.length ? <ul>{slice.agents.map(([agent, count]) => (
              <li key={agent}>{nice(agent)}: {count} of {slice.rounds} rounds</li>))}</ul> : <p>No agent records available.</p>}
          </div>
          {view.side === "attacker" && <div>
            <h3>Plant sites</h3>
            <p>Recorded plants at an identified site, out of {slice.rounds} attacking rounds. Plants without an identified site are not included.</p>
            {Object.keys(slice.plants).length ? <ul>{Object.entries(slice.plants).map(([site, count]) => (
              <li key={site}>{site}: {count} of {slice.rounds} rounds</li>))}</ul> : <p>No plants at an identified site were recorded.</p>}
          </div>}
          <div>
            <h3>First duels</h3>
            <Meter label="First duel won" rate={slice.entry.won} league={league.won} />
            <Meter label="Lost duels traded in 5 s" rate={slice.entry.traded} league={slice.entry.expected} tick="expected from spacing" />
            <Meter label="Rounds won after winning it" rate={slice.entry.convert} league={league.convert} />
            <Meter label="Teammate utility in the 4 s before" rate={slice.entry.supported} league={league.supported} />
            <p>Usually taken by {slice.entry.first.slice(0, 2).map(([n, k]) => `${n} (${k})`).join(" and ")}. The nearest teammate is {slice.entry.nearest} m away, league {league.nearest} m.</p>
          </div>
          <div>
            <h3>Utility still in hand</h3>
            <ClockChart t={index.method.clock_t} team={slice.clock} league={slice.league_clock} name={ready.name} />
            <p>Smokes, flashes and area denial held by living players. A low count alone does not make a team easier to beat: see How we know.</p>
          </div>
          <div>
            <h3>Operator</h3>
            <Meter label="Rounds started with one" rate={slice.operator.start} league={null} />
            {slice.operator.start.k > 0 ? <>
              <p>Held by {slice.operator.holders.map(([n, k]) => `${n} (${k})`).join(", ")}.</p>
              <Meter label="Rounds won with it" rate={slice.operator.win_with} league={slice.operator.win_without.k / Math.max(1, slice.operator.win_without.n)} tick="without it" />
            </> : <p>They have not started a round with one here.</p>}
            {slice.operator.kill_spots.length > 0 && <ul>{slice.operator.kill_spots.slice(0, 4).map((s) => (
              <li key={s.place + s.window}>{s.place}, {s.window.replace("-", " to ")}: {s.k} {s.k === 1 ? "kill" : "kills"}</li>))}</ul>}
          </div>
        </section>
        </> : <p>No {sideWord(view.side)} rounds of {ready.name} on {nice(map)} yet.</p>}
      </div>

      <div className="panel" hidden={tab !== "method"}>
        <MethodBand m={checks} synthetic={index.synthetic} leftOut={index.left_out} />
      </div>
      </main>
    </>
  );
}

function Toggle<T extends string>({ label, value, set, options }: { label: string; value: T; set: (v: T) => void; options: [T, string][] }) {
  return (
    <div className="toggle" role="group" aria-label={label}>
      {options.map(([v, l]) => <button key={v} aria-pressed={v === value} onClick={() => set(v)}>{l}</button>)}
    </div>
  );
}

function PatternList({ items, picked, onPick }: { items: Pattern[]; picked: Pattern | null; onPick: (p: Pattern) => void }) {
  return (
    <ol className="spots">
      {items.map((p, i) => (
        <li key={i} className={p === picked ? "picked" : ""}>
          <button onClick={() => onPick(p)} aria-expanded={p === picked}>
            <i className={p.gate ? "dot solid" : "dot"}>{i + 1}</i>
            <span>{nice(p.agent)} {nice(p.ability)}, {p.place}{p.phase !== "setup" && ` at ${clock(p.t)}`}</span>
            <b>{p.k}/{p.n}</b>
          </button>
          {p === picked && <Detail p={p} />}
        </li>
      ))}
    </ol>
  );
}

function Detail({ p }: { p: Pattern }) {
  const say = (r: Receipt) => `${r.date} vs ${r.vs}, map ${r.map_no}, round ${r.round}, ${r.won ? "won" : "lost"}`;
  return (
    <div className="detail">
      <p>
        {pct(p.k / p.n)} of rounds with {nice(p.agent)} that reached this phase before the plant or round end, 95% interval {pct(p.lo)} to {pct(p.hi)}. Seen on {p.maps_hit} of {p.maps} maps.{" "}
        {p.status === "holds" ? "Still true on the last two maps." : p.status === "fading" ? "Fading: rare on the last two maps." : "Too few maps to tell if it lasts."}
        {p.low_rate > 0.5 && " Positions were sampled once a second here, so they can be a few metres off."}
      </p>
      <ul>{p.receipts.map((r) => <li key={say(r)}>{say(r)}</li>)}</ul>
    </div>
  );
}
