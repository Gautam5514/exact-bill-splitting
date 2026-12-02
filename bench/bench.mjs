// Seeded, reproducible. Run: node research_paper/model/bench.mjs
import { split, settle, settleGreedy, verify, hamilton, Q } from "../src/index.js";

let seed = 20261121;
const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 2 ** 32);
const ri = (a, b) => a + Math.floor(rnd() * (b - a + 1));
const out = {};

// 1. Exact DP runtime vs number of unsettled people (no opposite pairs).
const dpRows = [];
for (const n of [12, 14, 16, 18, 20, 22]) {
  const times = [];
  for (let t = 0; t < (n >= 20 ? 5 : 20); t++) {
    const v = Array.from({ length: n }, () => BigInt(ri(1, 900000)) * (rnd() < 0.5 ? 1n : -1n));
    v[0] -= v.reduce((a, b) => a + b, 0n);
    const b = Object.fromEntries(v.map((x, i) => [`u${i}`, x]));
    // force exact path regardless of EXACT_LIMIT by temporarily testing <= limit only
    const t0 = performance.now(); const r = settle(b); times.push(performance.now() - t0);
    if (!verify(b, r.transfers)) throw new Error("invalid");
  }
  times.sort((a, b) => a - b);
  dpRows.push({ n, medianMs: +times[Math.floor(times.length / 2)].toFixed(1), maxMs: +times.at(-1).toFixed(1) });
}
console.log("EXACT SOLVER RUNTIME (Node, this machine)"); console.table(dpRows); out.dp = dpRows;

// 2. Groups built from real-looking expenses.
const group = (n, clustered) => {
  const net = {}; for (let i = 0; i < n; i++) net[`u${i}`] = 0n;
  const add = (payer, ids) => {
    const r = split({ id: `x${rnd()}`, type: "equal", total: BigInt(ri(1000, 200000)), participants: ids.map((i) => `u${i}`) });
    net[`u${payer}`] += r.shares.reduce((a, s) => a + s.minor, 0n);
    for (const s of r.shares) net[s.id] -= s.minor;
  };
  if (clustered) {
    for (let at = 0; at < n;) {
      const k = Math.min(n - at, ri(2, 4)); const g = [...Array(k).keys()].map((i) => i + at); at += k;
      if (k < 2) continue;
      for (let e = 0; e < ri(2, 6); e++) add(g[ri(0, k - 1)], g);
    }
  } else {
    for (let e = 0; e < ri(n, 3 * n); e++) {
      const ids = [...Array(n).keys()].sort(() => rnd() - 0.5).slice(0, ri(2, n));
      add(ids[ri(0, ids.length - 1)], ids);
    }
  }
  return net;
};
const cmp = [];
for (const clustered of [false, true]) for (const n of [6, 10, 14, 18, 24, 40, 100]) {
  const T = n >= 40 ? 60 : 200; let g = 0, o = 0, opt = 0, ms = 0;
  for (let t = 0; t < T; t++) {
    const b = group(n, clustered);
    const t0 = performance.now(); const r = settle(b); ms += performance.now() - t0;
    if (!verify(b, r.transfers)) throw new Error("invalid");
    g += settleGreedy(b).length; o += r.transfers.length; if (r.optimal) opt++;
  }
  cmp.push({ scenario: clustered ? "clustered" : "unstructured", n, greedy: +(g / T).toFixed(2), sem: +(o / T).toFixed(2),
    fewerPct: +(100 * (g - o) / g).toFixed(1), certifiedOptimalPct: +(100 * opt / T).toFixed(0), meanMs: +(ms / T).toFixed(1) });
}
console.log("SETTLEMENT: SEM vs largest-first greedy"); console.table(cmp); out.settlement = cmp;

// 3. Rounding error per share: legacy (round each, drift to payer) vs Hamilton.
let legacyWorst = 0, hamWorst = 0;
for (let t = 0; t < 100000; t++) {
  const n = ri(2, 12), T = ri(1, 5_000_000), q = T / n, base = Math.round(q);
  const legacy = Array(n).fill(base); legacy[0] += T - base * n;
  legacyWorst = Math.max(legacyWorst, ...legacy.map((x) => Math.abs(x - q)));
  const r = split({ id: `r${t}`, type: "equal", total: BigInt(T), participants: [...Array(n).keys()].map(String) });
  hamWorst = Math.max(hamWorst, r.maxError);
}
out.rounding = { legacyWorstPaise: +legacyWorst.toFixed(3), hamiltonWorstPaise: +hamWorst.toFixed(3) };
console.log("ROUNDING worst |share - exact| (paise) over 100k bills:", out.rounding);

// 4. Itemized: round per item (common practice) vs once per person (SEM).
let perItemWorst = 0, semWorst = 0;
for (let t = 0; t < 20000; t++) {
  const people = ["a", "b", "c", "d"];
  const items = Array.from({ length: ri(3, 15) }, (_, i) => ({ name: `i${i}`, minor: ri(100, 50000), users: people.filter(() => rnd() < 0.6) }))
    .filter((it) => it.users.length);
  if (!items.length) continue;
  const T = items.reduce((a, it) => a + it.minor, 0);
  const exact = new Map(people.map((p) => [p, 0])), perItem = new Map(people.map((p) => [p, 0]));
  for (const it of items) {
    const parts = hamilton(it.users, it.users.map(() => new Q(BigInt(it.minor), BigInt(it.users.length))), { tieBreak: "order" });
    it.users.forEach((u, i) => { exact.set(u, exact.get(u) + it.minor / it.users.length); perItem.set(u, perItem.get(u) + Number(parts[i])); });
  }
  const r = split({ id: `it${t}`, type: "itemized", total: BigInt(T), items });
  for (const p of people) {
    perItemWorst = Math.max(perItemWorst, Math.abs(perItem.get(p) - exact.get(p)));
    const s = r.shares.find((x) => x.id === p); if (s) semWorst = Math.max(semWorst, Math.abs(Number(s.minor) - exact.get(p)));
  }
}
out.itemized = { perItemRoundingWorstPaise: +perItemWorst.toFixed(3), semWorstPaise: +semWorst.toFixed(3) };
console.log("ITEMIZED worst person error (paise):", out.itemized);

// 5. Who gets the odd paisa over many bills: payer-absorbs vs hash.
const people = ["a", "b", "c"]; const bias = { payer: { a: 0, b: 0, c: 0 }, hash: { a: 0, b: 0, c: 0 } };
for (let t = 0; t < 30000; t++) {
  const payer = rnd() < 0.6 ? "a" : people[ri(1, 2)]; // "a" pays most bills
  for (const mode of ["payer", "hash"]) {
    const r = split({ id: `f${t}`, type: "equal", total: BigInt(ri(1, 100000) * 3 + 1), participants: people, tieBreak: mode, payerId: payer });
    const q = Number(r.shares.reduce((a, s) => a + s.minor, 0n)) / 3;
    for (const s of r.shares) bias[mode][s.id] += Number(s.minor) - q;
  }
}
for (const m of Object.keys(bias)) for (const k of people) bias[m][k] = +bias[m][k].toFixed(1);
out.oddPaisaBias = bias;
console.log("CUMULATIVE ODD-PAISA BIAS over 30k bills where 'a' pays 60% (paise):", bias);

import { writeFileSync } from "node:fs";
writeFileSync(new URL("./bench-results.json", import.meta.url), JSON.stringify(out, null, 2));
