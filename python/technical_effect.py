"""Measure the technical effect claimed in the patent draft:
peak memory and wall time of (a) one monolithic exact DP over the whole group
vs (b) LGD (learned blocks of <= B people, exact DP per block).
Run: python3 research_paper/colab/technical_effect.py
"""
import pathlib, time, tracemalloc, json, random, platform

src = pathlib.Path(__file__).with_name("lgd_cells.py").read_text()
src = src.split("# %% [markdown]\n# ## 7.")[0]          # everything up to evaluation
ns = {"__name__": "lgd"}
exec(compile(src, "lgd_cells.py", "exec"), ns)            # trains the pair model
zero_sum_groups, gen_group, solve_lgd, verify = ns["zero_sum_groups"], ns["gen_group"], ns["solve_lgd"], ns["verify"]

def measure(fn):
    tracemalloc.start(); t0 = time.perf_counter(); out = fn()
    dt = time.perf_counter() - t0; _, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
    return out, dt, peak

rows = []
r = random.Random(7)
# (a) monolithic exact DP, measured where it is still feasible
for n in (12, 14, 16, 18, 20, 22):
    vals = [r.randint(-900000, 900000) for _ in range(n)]
    _, dt, peak = measure(lambda: zero_sum_groups(vals))
    rows.append({"method": "monolithic exact DP", "n_active": n, "ms": round(dt * 1000, 1), "peak_MB": round(peak / 2**20, 1), "measured": True})
# extrapolate the monolithic DP (memory grows x2 per extra person)
last = rows[-1]
for n in (30, 60, 100, 200):
    rows.append({"method": "monolithic exact DP", "n_active": n, "ms": None,
                 "peak_MB": round(last["peak_MB"] * 2 ** (n - last["n_active"]), 1), "measured": False})
# (b) LGD on whole groups
for n in (30, 60, 100, 200):
    t_all, p_all, k = 0.0, 0, 10
    for _ in range(k):
        bal, ex, _ = gen_group(n, 0.1, r)
        tr, dt, peak = measure(lambda: solve_lgd(bal, ex))
        assert verify(bal, tr)
        t_all += dt; p_all = max(p_all, peak)
    rows.append({"method": "LGD (blocks <= 16)", "n_active": n, "ms": round(t_all / k * 1000, 1), "peak_MB": round(p_all / 2**20, 1), "measured": True})

for row in rows: print(row)
meta = {"machine": platform.platform(), "python": platform.python_version(), "B": ns["B"]}
json.dump({"meta": meta, "rows": rows}, open(pathlib.Path(__file__).with_name("technical_effect.json"), "w"), indent=2)
print("saved technical_effect.json", meta)
