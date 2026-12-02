# exact-bill-splitting

[![CI](https://github.com/Gautam5514/exact-bill-splitting/actions/workflows/ci.yml/badge.svg)](https://github.com/Gautam5514/exact-bill-splitting/actions/workflows/ci.yml)
[![npm](https://img.shields.io/npm/v/exact-bill-splitting.svg)](https://www.npmjs.com/package/exact-bill-splitting)
[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.24421986-blue)](https://doi.org/10.5281/zenodo.24421986)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Live demo](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Live%20demo-yellow)](https://huggingface.co/spaces/softgpt9299/exact-bill-splitting)

Exact, provably fair bill splitting and minimum-transfer debt settlement for shared-expense apps. Zero dependencies, ESM, TypeScript types included.

**[Try the live demo](https://huggingface.co/spaces/softgpt9299/exact-bill-splitting)**: split a bill or settle a group in your browser, no install needed.

- **Exact money.** Everything is integer minor units (paise, cents) and exact `BigInt` fractions. No floating point ever touches money.
- **Fair rounding, with a guarantee.** One largest-remainder (Hamilton) rounding per person: shares **always sum to the bill exactly**, and each share is **within one minor unit** of its exact value. Leftover units rotate fairly across bills, instead of always landing on the payer.
- **Every split type.** Equal, exact, percent, shares, adjustment, itemised receipts with tax, tip, fees and coupons, nights/days stayed, shared taxi with drop-offs, and day-based proration.
- **Fewest payments, proved.** Settle-up finds the provably minimum number of transfers for groups with up to 20 members still owing or owed. Larger groups get a valid plan within 3/2 of the minimum. Every plan is independently verified, with a greedy fallback.

## Install

```bash
npm install exact-bill-splitting
```

Requires Node.js 18+ (uses `BigInt`). Works in browsers and React Native with any ESM bundler.

## Quick start

```js
import { split, netBalances, settle, toMinor, formatMinor } from "exact-bill-splitting";

// Rs 100.00 between three people: 33.34 + 33.33 + 33.33, never 99.99 or 100.01
const dinner = split({ id: "dinner-42", type: "equal", total: toMinor("100.00"), participants: ["a", "b", "c"] });
dinner.shares; // [{ id, minor: 3334n | 3333n, exact: "10000/3" }, ...]

// Record who paid, net everyone, settle up
const balances = netBalances([
  { payers: [{ id: "a", minor: toMinor("100.00") }], shares: dinner.shares },
]);
const plan = settle(balances);
for (const t of plan.transfers) console.log(`${t.from} pays ${t.to} ${formatMinor(t.minor)}`);
plan.optimal; // true: proved fewest possible payments
```

The runnable example [`examples/trip.mjs`](examples/trip.mjs) walks through a full trip (`npm run example`).

## Split types

All `total` and `minor` values are integers in minor units (`bigint` or safe integer `number`). Use `toMinor("12.50", "INR")` to convert from decimal strings.

| `type` | Input | Rule |
|---|---|---|
| `equal` | `participants` | `total / n` |
| `exact` | `amounts: [{ id, minor }]` | Must sum to `total` exactly |
| `percent` | `percents: [{ id, percent }]` | Decimal-exact; must sum to 100 |
| `shares` | `shares: [{ id, shares }]` | Proportional to weights |
| `adjustment` | `participants`, `adjustments: { id: minor }` | Fixed extra per person, the rest equally |
| `segments` | `segments: [{ cost, present }]` | Each night/day/leg split among those present (Shapley value) |
| `route` | `riders: [{ id, meter }]` in drop-off order | Each leg shared by riders still in the car |
| `itemized` | `items`, optional `charges` | Items by who had them; tax/tip/service proportional to the items they apply to; flat fees equal; coupons proportional and capped |

```js
split({
  type: "itemized",
  total: toMinor("2675"),
  items: [
    { name: "Thali", minor: toMinor("1200"), users: ["a", "b"] },
    { name: "Biryani", minor: toMinor("500"), users: ["c"] },
    { name: "Drinks", minor: toMinor("800"), users: ["a", "b", "c", "d"] },
  ],
  charges: [
    { kind: "discount", minor: toMinor("200") },
    { kind: "tax", rate: "5" },
    { kind: "tip", rate: "10" },
  ],
});
```

Every result is `{ shares: [{ id, minor, exact }], maxError }`, where `maxError < 1` minor unit is guaranteed.

### Who gets the leftover paisa?

Set `tieBreak` on any bill:

- `"hash"` (default): a stable hash of the bill `id` and member, so the extra unit rotates fairly across bills.
- `"payer"`: the payer first (Splitwise-style).
- `"order"`: input order.

## Settlement

```js
const plan = settle({ asha: 10794n, bunty: -3931n, chirag: -5799n, deepa: -1064n });
// plan.transfers  -> [{ from, to, minor }]
// plan.optimal    -> true when proved minimal
// plan.lowerBound -> certified lower bound on the number of transfers
// plan.groups     -> the zero-sum groups settled independently ("why this payment")
```

- **Exact** for up to `EXACT_LIMIT` (20) members with non-zero balance, after cancelling exactly opposite balances. It uses an O(n·2ⁿ) subset dynamic program; 20 members take about 56 ms on a laptop.
- **Above that:** small zero-sum groups are packed and the rest is settled greedily. The plan is always valid, moves the least total money, and is within 3/2 of the minimum.
- **Verified:** every plan is checked by `verify()` (positive integer amounts, no self-payments, every balance cleared). On any failure it falls back to `settleGreedy()`.

## Other helpers

| Function | Purpose |
|---|---|
| `toMinor(decimal, currency)` / `formatMinor(minor, currency)` | Exact decimal ↔ minor units (ISO 4217 exponents: INR, USD, EUR, JPY, KWD, …) |
| `convert(minor, from, to, rate)` | Convert once at a frozen rate (half-up) |
| `prorate(total, [{ id, days }])` | Split a recurring bill by days present |
| `netBalances(entries)` | Multi-payer ledger → net balance per member |
| `hamilton(ids, quotas, options)` | Largest-remainder rounding of exact `Q` quotas |
| `Q` | Exact rational arithmetic on `BigInt` |

## Guarantees and the paper

The guarantees above are proved in:

> Gautam Pandit. *Exact bill splitting and minimum-transfer debt settlement: an integer model and a prediction-robust block decomposition.* Preprint, 2026. https://doi.org/10.5281/zenodo.24421986

Known results are credited in the paper, including Verhoeff (2004) for the n − Z settlement characterisation and NP-hardness, and Balinski and Young for Hamilton rounding. See [`CITATION.cff`](CITATION.cff) to cite this software.

## Repository layout

| Folder | Contents |
|---|---|
| `src/` | The library (published to npm) |
| `test/` | Tests, including a brute-force optimality oracle (`npm test`) |
| `bench/` | Seeded benchmark behind the paper's numbers (`npm run bench`) |
| `examples/` | Runnable examples |
| `python/` | Learned block decomposition prototype and Colab notebook (research only, not published to npm) |
| `results/` | Raw outputs behind every number in the paper |

## Development

```bash
npm test        # 18 tests, including exactness and brute-force optimality checks
npm run bench   # reproduce the paper's benchmark (seeded)
npm run example
```

## License

MIT © Gautam Pandit
