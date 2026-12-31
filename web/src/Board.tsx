import { useState } from "react";
import { against, buyName, evenRound, expected, matchLabel, parts, read, type Round, sentence, surprises, thousands } from "./rounds";
import { nice, pct } from "./text";
import type { BoardCheck, Match } from "./types";

type Props = { name: string; map: string; matches: Match[]; per400: number; check: BoardCheck };

/** One match, round by round: the win chance before each round, what it rests on, and what happened. */
export function Board({ name, map, matches, per400, check }: Props) {
  const [pick, setPick] = useState(0);
  const [at, setAt] = useState<number | null>(null);
  const m = matches[pick]!;
  const rounds = m.rounds.map(read);
  const top = Math.max(30000, ...rounds.flatMap((r) => [r.gear, r.foeGear]));
  const odd = surprises(rounds);
  const lifts = check.tests.map((t) => Math.round(t.per_ultimate * 100));
  const cell = (r: Round) => ({ className: r.n === at ? "on" : undefined, onPointerEnter: () => setAt(r.n), onClick: () => setAt(r.n) });
  const jump = (n: number) => {
    setAt(n);
    document.getElementById(`round-${n}`)?.scrollIntoView({ block: "nearest", inline: "center" });
  };
  const few = Math.min(...m.seen) < 5;
  const missing = rounds[rounds.length - 1]!.n - rounds.length;

  return (
    <section className="board">
      <div className="head">
        <h2>Round by round against {m.vs}</h2>
        <label>Match<select id="match" value={pick} onChange={(e) => { setPick(Number(e.target.value)); setAt(null); }}>
          {matches.map((q, i) => <option key={i} value={i}>{matchLabel(q)}</option>)}</select></label>
      </div>
      <p className="base">
        {nice(map)}, map {m.map_no} of the series. {name} won {m.score[0]} of {rounds.length} rounds, and the chances below add up to {expected(rounds).toFixed(1)}.
        {" "}{m.edge === 0 ? "The two teams were rated level before the map." : <>
          They were rated {Math.abs(m.edge)} points {m.edge > 0 ? "above" : "below"} {m.vs} before the map, worth {pct(evenRound(m.edge, per400))} in a round with equal equipment.</>}
        {few && ` The rating is rough: it rests on ${m.seen[0]} earlier ${m.seen[0] === 1 ? "map" : "maps"} for ${name} and ${m.seen[1]} for ${m.vs}.`}
        {missing > 0 && ` The data lacks ${missing} ${missing === 1 ? "round" : "rounds"} of this map.`}
      </p>

      <div className="under">
          <h3>Rounds to rewatch first</h3>
          {odd.length === 0 ? <p>No round went clearly against the chance.</p> : <ol className="spots">
            {odd.map((r) => <li key={r.n} className={r.n === at ? "picked" : ""}><button onClick={() => jump(r.n)}>
              <i className={r.won ? "dot solid" : "dot"}>{r.n}</i>
              <span>{r.won ? "Won" : "Lost"} {r.side}, {r.pistol ? "pistol round" : `${buyName(r.gear)} against ${buyName(r.foeGear)}`}</span>
              <b>{pct(r.chance)}</b></button></li>)}</ol>}
        </div>

      <p className="readout">{at === null ? "Point at a round, or tap it, to read its numbers." : sentence(rounds.find((r) => r.n === at)!)}</p>
      <div className="scroll" tabIndex={0} role="group" aria-label="Rounds of the match, scrolls sideways">
        <table className="rounds">
          <thead>
            <tr><td />{parts(rounds).map(([p, n], i) => <th key={i} colSpan={n} scope="colgroup" className="part"><span>{p}</span></th>)}</tr>
            <tr>
              <th scope="row">Round</th>
              {rounds.map((r) => <th key={r.n} scope="col" {...cell(r)}>
                <button id={`round-${r.n}`} aria-pressed={r.n === at} aria-label={sentence(r)} onFocus={() => setAt(r.n)}>{r.n}</button></th>)}
            </tr>
          </thead>
          <tbody>
            <tr className="odds">
              <th scope="row">Win chance<small><i className="dot solid" />won <i className="dot" />lost</small>
                <span className="axis" aria-hidden="true"><span>100%</span><span>50%</span><span>0%</span></span></th>
              {rounds.map((r) => <td key={r.n} {...cell(r)}><div className="lane">
                <i className="stem" style={{ bottom: pct(Math.min(r.chance, 0.5)), height: pct(Math.abs(r.chance - 0.5)) }} />
                <i className={r.won ? "dot solid" : "dot"} style={{ bottom: pct(r.chance) }} />
                <span className={against(r) ? r.won ? "low" : "high" : "sr"} style={{ bottom: pct(r.chance) }}>{pct(r.chance)}</span>
              </div></td>)}
            </tr>
            <tr className="result"><th scope="row">Result</th>
              {rounds.map((r) => <td key={r.n} {...cell(r)}>{r.won ? <b>W</b> : "L"}</td>)}</tr>
            <tr className="gear">
              <th scope="row">Equipment<small><i className="us" />{name}</small><small><i className="them" />{m.vs}</small></th>
              {rounds.map((r) => <td key={r.n} {...cell(r)}><div className="pair">
                <i className="us" style={{ height: pct(r.gear / top) }} /><i className="them" style={{ height: pct(r.foeGear / top) }} />
                <span className="sr">{thousands(r.gear)} against {thousands(r.foeGear)}</span></div></td>)}
            </tr>
            <tr className="ults"><th scope="row">Ultimates ready<small>{name}</small></th>
              {rounds.map((r) => <td key={r.n} {...cell(r)}>{r.ults > r.foeUlts ? <b>{r.ults}</b> : r.ults}</td>)}</tr>
            <tr className="ults"><th scope="row"><small>{m.vs}</small></th>
              {rounds.map((r) => <td key={r.n} {...cell(r)}>{r.foeUlts > r.ults ? <b>{r.foeUlts}</b> : r.foeUlts}</td>)}</tr>
          </tbody>
        </table>
      </div>

      <details className="how">
        <summary>How to read it</summary>
          <p>The chance rests on two things: the equipment of both teams and their strength before the map. In pistol rounds it is strength alone. A round to rewatch was lost at 65% or more, or won at 35% or less.</p>
          <p>Equipment is the value of everything a team carries. Under 10k is an eco, under 20k a light buy, and from 20k a full buy.</p>
          <p>Ready ultimates are shown but not counted. One more than the opponent went with about {Math.min(...lifts)} to {Math.max(...lifts)} points more, too little to change the picture.
            {rounds.some((r) => r.n > 24) && " Overtime sets every ultimate 3 points short before each round, so it starts with none ready."}</p>
          <p>Use it to review a match. It says how rounds like this one usually go, not why this one was won.</p>
      </details>
    </section>
  );
}
