import { useState } from "react";
import type { Beside, Card, Method, Side, TeamPlan, TeamRef } from "./types";
import { nice, pct } from "./text";
import { DO, LEVELS, MOVES, peerName, type Proof, proofs, type Ready, standing, TITLES, verdict } from "./planRules";

type Props = {
  own: TeamRef; foe: TeamRef; map: string; mine: TeamPlan; ready: Ready[]; checks: Method;
  onShow: (c: Card, side: Side) => void;
};

/** Three things to prepare for one opponent. Each says how good its proof is, and none promises a win chance. */
export function WinPlan({ own, foe, map, mine, ready, checks, onShow }: Props) {
  const p = proofs(checks);
  const [open, setOpen] = useState(-1);
  const more = (i: number) => (
    <button className="more" aria-expanded={open === i} onClick={() => setOpen(open === i ? -1 : i)}>{open === i ? "Hide details" : "Details"}</button>
  );
  const card = (i: number, title: string, summary: string, proof: Proof, body: React.ReactNode) => (
    <li className={open === i ? "card open" : "card"}>
      <span className="num">0{i + 1}</span>
      <h3>{title}</h3>
      <p className="sum">{summary}</p>
      <div className="foot"><Strength p={proof} />{more(i)}</div>
      <div className="body">{body}</div>
    </li>
  );
  const down = mine.down;
  return (
    <section className="winplan">
      <h2>Win plan against {foe.name} on {nice(map)}</h2>
      <p className="base">Three things to prepare, each with how well it is proven. No win chance is promised. {own.name}&apos;s own numbers come from all maps its current five played in {mine.when}.</p>
      <ol className="plays">
        <li className={open === 0 ? "hero open" : "hero"}>
          <div className="pitch">
            <span className="kicker">Priority 01</span>
            <h3>{TITLES.move}</h3>
            <p>{DO.move}</p>
            <div className="foot"><Strength p={{ ...p.down, label: "Strong when a player down, medium when up" }} />{more(0)}</div>
          </div>
          <div className={standing(down) === "few" ? "score few" : "score"}>
            <p className="when">How often you go together when you lose the first player (4v5)</p>
            <div className="figures">
              <div className="you"><b>{down.n ? pct(down.k / down.n) : "no data"}</b><span>{own.name}</span></div>
              {down.peers && standing(down) !== "few" && <><i aria-hidden="true">VS</i><div className="peers"><b>{pct(down.peers.rate)}</b><span>{peerName(down)}</span></div></>}
            </div>
            <small>{down.k} of {down.n}{down.n > 0 && `, 95% interval ${pct(down.lo)} to ${pct(down.hi)}`}</small>
            <p className="say">{verdict(down, "move")}</p>
          </div>
          <div className="body">
            <div className="cases">
              {MOVES.map(([k, label]) => (
                <div key={k}>
                  <Compare label={label} b={mine[k]} />
                  <p>{verdict(mine[k], "move")}</p>
                  <Evidence p={p[k]} />
                </div>
              ))}
            </div>
          </div>
        </li>
        {card(1, TITLES.ready(foe.name), ready.length ? ready.slice(0, 2).map((r) => r.title).join(". ") + "." : "No habit stands out on this map.", p.habits, <>
          {ready.length === 0 && <p>Do not plan around one.</p>}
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
        </>)}
        {card(2, TITLES.force, verdict(mine.force, "force"), p.force, <>
          <p>{DO.force}</p>
          <Compare label="You force after a loss, with 10k to 20k to spend" b={mine.force} />
          <Evidence p={p.force} />
        </>)}
      </ol>
    </section>
  );
}

/** Your share beside your peers' share, as two bars on one scale. */
function Compare({ label, b }: { label: string; b: Beside }) {
  const mine = b.n ? b.k / b.n : 0;
  return (
    <div className="compare">
      <p className="label">{label}</p>
      <div className="line you"><span>You</span><span className="rail"><i style={{ width: pct(mine) }} /></span><b>{b.n ? pct(mine) : "no data"}</b></div>
      {b.peers && <div className="line"><span>Others</span><span className="rail"><i style={{ width: pct(b.peers.rate) }} /></span><span>{pct(b.peers.rate)}</span></div>}
      <small>{b.k} of {b.n}{b.n > 0 && `, 95% interval ${pct(b.lo)} to ${pct(b.hi)}`}{b.peers && `, compared with ${peerName(b)}`}</small>
    </div>
  );
}

function Strength({ p }: { p: Proof }) {
  return (
    <span className="evidence">
      <i aria-hidden="true">{[1, 2, 3].map((n) => <i key={n} className={n <= LEVELS[p.level] ? "on" : ""} />)}</i>
      <span>{p.label}</span>
    </span>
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
