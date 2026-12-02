# Changelog

## 0.1.0 (2026-12-02)

First npm release.

- Exact integer money (`toMinor`, `formatMinor`, `convert`) and exact `BigInt` fractions (`Q`).
- `split()` for equal, exact, percent, shares, adjustment, segments, route and itemized bills, with largest-remainder rounding: shares sum exactly, each within one minor unit, and three tie-break modes.
- `prorate()` and `netBalances()` for recurring bills and multi-payer ledgers.
- `settle()`: proved minimum transfers for up to 20 non-zero members, a 3/2 guarantee above that, independent `verify()` with greedy fallback, and a certified lower bound.
- TypeScript declarations.
