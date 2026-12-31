import { Meter } from "./Charts";
import type { Beside, Card, Method, Side, TeamPlan, TeamRef } from "./types";
import { byCircuit, nice } from "./text";
import { DO, LEVELS, MOVES, peerName, type Proof, proofs, type Ready, TITLES, verdict } from "./planRules";

type Props = {
  own: TeamRef; foe: TeamRef; teams: TeamRef[]; map: string; mine: TeamPlan; ready: Ready[]; checks: Method;
  setOwn: (id: string) => void; onShow: (c: Card, side: Side) => void;
};

/** Three things to prepare for one opponent. Each says how good its proof is, and none promises a win chance. */
export function WinPlan({ own, foe, teams, map, mine, ready, checks, setOwn, onShow }: Props) {
  const p = proofs(checks);
  const beside = (b: Beside, label: string) => (
    <Meter label={label} rate={b} league={b.peers?.rate ?? null} tick={peerName(b)} />
  );
  return (
    <section className="winplan">
      <div className="head">
        <h2>Win plan against {foe.name} on {nice(map)}</h2>
        <label>Your team<select id="own" value={own.id} onChange={(e) => setOwn(e.target.value)}>
          {byCircuit(teams.filter((t) => t.id !== foe.id)).map(([group, list]) => (
            <optgroup key={group} label={group}>{list.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</optgroup>))}</select></label>
      </div>
      <p className="base">Three things to prepare, each with how well it is proven. No win chance is promised. {own.name}&apos;s own numbers come from all maps its current five played in {mine.when}.</p>
      <ol className="cols">
        <li>
          <h3><span>1</span>{TITLES.move}</h3>
          <p className="do">{DO.move}</p>
          {MOVES.map(([k, label]) => (
            <div key={k} className="case">
              {beside(mine[k], label)}
              <p>{verdict(mine[k], "move")}</p>
              <Evidence p={p[k]} />
            </div>
          ))}
        </li>
        <li>
          <h3><span>2</span>{TITLES.ready(foe.name)}</h3>
          {ready.length === 0 && <p>No habit stands out on this map. Do not plan around one.</p>}
          <ul>
            {ready.map((r) => (
              <li key={r.title + r.fact}>
                <p><b>{r.title}</b></p>
                <p>{r.fact}{r.card && <button className="link" onClick={() => onShow(r.card!, r.side!)}>Show on the map</button>}</p>
                <p className="do">{r.do}</p>
              </li>
            ))}
          </ul>
          <Evidence p={p.habits} />
        </li>
        <li>
          <h3><span>3</span>{TITLES.force}</h3>
          <p className="do">{DO.force}</p>
          <div className="case">
            {beside(mine.force, "You force after a loss, with 10k to 20k to spend")}
            <p>{verdict(mine.force, "force")}</p>
            <Evidence p={p.force} />
          </div>
        </li>
      </ol>
    </section>
  );
}

function Evidence({ p }: { p: Proof }) {
  return (
    <p className="evidence">
      <i aria-hidden="true">{[1, 2, 3].map((n) => <i key={n} className={n <= LEVELS[p.level] ? "on" : ""} />)}</i>
      <span><b>{p.label}.</b> {p.why}</span>
    </p>
  );
}
