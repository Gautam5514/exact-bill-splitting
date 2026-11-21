# Exact bill splitting and minimum-transfer debt settlement

Code and results for the paper *Exact bill splitting and minimum-transfer debt settlement: an integer model and a prediction-robust block decomposition* by Gautam Pandit (submitted to the Open Journal of Mathematical Optimization).

## What is here

| Folder | Contents |
|---|---|
| `js/` | **EM exact core** (`sem.js`, dependency-free JavaScript). It computes exact rational quotas for every split type, applies largest-remainder (Hamilton) rounding, nets the ledger in integers, and settles with exact opposite-pair cancellation, an exact O(n·2^n) dynamic program for up to 20 active members, packing above that, and an independent verifier with greedy fallback. `sem.test.mjs` holds 18 tests, including a brute-force oracle; `bench.mjs` is the seeded benchmark. |
| `python/` | **Learned block decomposition (LGD) prototype.** `lgd_cells.py` is the full pipeline: simulator, exact DP, pair features, gradient-boosted classifier, Louvain blocks, evaluation with certified lower bounds. `SEM_learned_decomposition.ipynb` is the same code as a Colab notebook. `technical_effect.py` measures memory and time. |
| `results/` | Raw outputs behind every number in the paper |

## Reproduce

```bash
# exact core: tests and benchmark (Node 18+)
cd js && node --test && node bench.mjs

# learned decomposition (Python 3.10+)
pip install numpy networkx scikit-learn torch pandas
cd python && python lgd_cells.py && python technical_effect.py
```

All experiments are seeded (`20261121`) and use synthetic data only.

## Guarantees (proved in the paper)

- Shares sum **exactly** to the bill, and each share is within **one minor unit** of its exact quota.
- Every settlement plan conserves every balance and moves the minimum total amount.
- The plan is the **proved minimum** number of transfers for groups with up to 20 active members, and within **3/2** of the minimum otherwise.

## License

MIT. See `LICENSE`.
