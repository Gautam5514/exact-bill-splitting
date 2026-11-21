# %% [markdown]
# # SEM: Learned Graph Decomposition (LGD) for large-group debt settlement
#
# **Problem.** Finding the fewest payments that clear a group's debts is n − Z (Z = the most
# disjoint zero-sum subgroups). It is strongly NP-hard (Verhoeff 2004). The exact DP is
# O(n·2ⁿ): fine up to about 20 people, impossible at 100.
#
# **Idea.** Real groups have structure: rooms, couples, trip legs. Learn, from the
# *expense co-participation graph*, which people end up in the same zero-sum subgroup.
# Cut the group into blocks of ≤ B people and run the **exact** DP inside each block.
#
# **Safety.** The model only *proposes* blocks. Only subsets whose balances sum to exactly 0 are
# accepted, and every plan is verified. A wrong prediction can cost optimality, never correctness
# ("algorithms with predictions", Mitzenmacher & Vassilvitskii 2020).
#
# Labels come from the exact solver on small simulated groups, so they are free, perfect and contain **no user data**.

# %%
import numpy as np, random, time, math, json, itertools
from collections import defaultdict
import networkx as nx
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score

SEED = 20261121
B = 16                      # exact block size (DP cost B*2^B)
rng = random.Random(SEED); np.random.seed(SEED)
print("numpy", np.__version__, "| networkx", nx.__version__)

# %% [markdown]
# ## 1. Group simulator
# Members form sub-teams (2–6 people). Most bills stay inside a team. A fraction `cross` of
# bills mixes two teams. Amounts are integer paise split by Hamilton, exactly as in `sem.js`.

# %%
def hamilton_equal(total, k, salt):
    base, left = divmod(total, k)
    order = sorted(range(k), key=lambda i: hash((salt, i)) & 0xffffffff)
    return [base + (1 if i in set(order[:left]) else 0) for i in range(k)]

def gen_group(n, cross, r):
    members = list(range(n)); r.shuffle(members)
    teams, at = [], 0
    while at < n:
        k = min(n - at, r.randint(2, 6))
        if n - at - k == 1: k += 1
        teams.append(members[at:at + k]); at += k
    team_of = {m: t for t, ms in enumerate(teams) for m in ms}
    expenses = []
    for t in teams:
        for _ in range(r.randint(2, 5)):
            ids = t if r.random() < 0.7 else r.sample(t, r.randint(2, len(t))) if len(t) > 2 else t
            expenses.append((r.choice(ids), list(ids), r.randint(1000, 300000)))
    for _ in range(int(cross * len(expenses))):
        a, b = r.sample(range(len(teams)), 2) if len(teams) > 1 else (0, 0)
        ids = list({*r.sample(teams[a], min(2, len(teams[a]))), *r.sample(teams[b], min(2, len(teams[b])))})
        if len(ids) >= 2: expenses.append((r.choice(ids), ids, r.randint(1000, 300000)))
    bal = [0] * n
    for e_i, (payer, ids, amt) in enumerate(expenses):
        bal[payer] += amt
        for i, s in zip(ids, hamilton_equal(amt, len(ids), e_i)): bal[i] -= s
    assert sum(bal) == 0
    return bal, expenses, teams

bal, ex, teams = gen_group(12, 0.1, rng)
print("teams:", teams, "\nbalances (paise):", bal)

# %% [markdown]
# ## 2. Exact solver (vectorised numpy DP)
# `dp[S] = max_{i∈S} dp[S∖i] + [Σ_S = 0]`, processed layer by layer (by popcount).
# On a set that does not sum to 0, the zero-sum prefixes of the best removal chain give the most
# disjoint zero-sum subsets. The remainder is the leftover.

# %%
_layers = {}
def _layer_masks(n):
    if n not in _layers:
        m = np.arange(1 << n, dtype=np.int64)
        pc = np.zeros(1 << n, dtype=np.int8)
        for i in range(n): pc += ((m >> i) & 1).astype(np.int8)
        _layers[n] = [m[pc == k] for k in range(n + 1)]
    return _layers[n]

def zero_sum_groups(vals):
    """vals: list of ints. Returns (groups as index lists, leftover index list)."""
    n = len(vals)
    if n == 0: return [], []
    s = np.zeros(1 << n, dtype=np.int64)
    for i in range(n): s[1 << i: 1 << (i + 1)] = s[: 1 << i] + vals[i]
    z = (s == 0).astype(np.int16)
    dp = np.zeros(1 << n, dtype=np.int16)
    for layer in _layer_masks(n)[1:]:
        best = np.full(layer.shape, -1, dtype=np.int16)
        for i in range(n):
            has = ((layer >> i) & 1).astype(bool)
            cand = np.where(has, dp[layer ^ (1 << i)], -1)
            np.maximum(best, cand, out=best)
        dp[layer] = best + z[layer]
    # backtrack a removal chain
    m, order = (1 << n) - 1, []
    while m:
        bits = [i for i in range(n) if m >> i & 1]
        i = max(bits, key=lambda i: dp[m ^ (1 << i)])
        order.append(i); m ^= 1 << i
    order.reverse()
    groups, cur, acc = [], [], 0
    for i in order:
        cur.append(i); acc += vals[i]
        if acc == 0: groups.append(cur); cur = []
    return groups, cur

def brute_Z(vals):
    n = len(vals); best = [0] * (1 << n); sm = [0] * (1 << n)
    for m in range(1, 1 << n):
        sm[m] = sum(vals[i] for i in range(n) if m >> i & 1)
        b = 1 if sm[m] == 0 else 0
        sub = (m - 1) & m
        while sub:
            if sm[sub] == 0: b = max(b, best[sub] + best[m ^ sub])
            sub = (sub - 1) & m
        best[m] = b
    return best[-1]

# correctness check against brute force
for _ in range(200):
    v = [rng.randint(-30, 30) for _ in range(rng.randint(2, 9))]; v[0] -= sum(v)
    v = [x for x in v if x]
    if v: assert len(zero_sum_groups(v)[0]) == brute_Z(v)
print("exact DP matches brute force on 200 random cases")
t0 = time.time(); zero_sum_groups([rng.randint(-900000, 900000) for _ in range(B)]); print(f"DP at B={B}: {time.time()-t0:.2f}s")

# %% [markdown]
# ## 3. Settlement pipeline: transfers, verifier, baselines

# %%
def clear(ids, bal):
    """Debtors pay creditors; zero-sum set of k people -> <= k-1 transfers."""
    cr = sorted([[bal[i], i] for i in ids if bal[i] > 0], reverse=True)
    db = sorted([[-bal[i], i] for i in ids if bal[i] < 0], reverse=True)
    out, a, b = [], 0, 0
    while a < len(db) and b < len(cr):
        p = min(db[a][0], cr[b][0]); out.append((db[a][1], cr[b][1], p))
        db[a][0] -= p; cr[b][0] -= p
        if db[a][0] == 0: a += 1
        if cr[b][0] == 0: b += 1
    return out

def verify(bal, tr):
    net = list(bal)
    for f, t, p in tr:
        if p <= 0 or f == t: return False
        net[f] += p; net[t] -= p
    return all(x == 0 for x in net)

def pair_cancel(ids, bal):
    wait, groups = defaultdict(list), []
    for i in ids:
        if wait[-bal[i]]: groups.append([wait[-bal[i]].pop(), i])
        else: wait[bal[i]].append(i)
    return groups, [i for l in wait.values() for i in l]

def pack_small(ids, bal):
    rest, groups, changed = list(ids), [], True
    while changed and len(rest) >= 3:
        changed = False; pos = defaultdict(list)
        for k, i in enumerate(rest): pos[bal[i]].append(k)
        hit = None
        for a in range(len(rest)):
            for c in range(a + 1, len(rest)):
                for k in pos.get(-(bal[rest[a]] + bal[rest[c]]), []):
                    if k not in (a, c): hit = (a, c, k); break
                if hit: break
            if hit: break
        if hit:
            groups.append([rest[k] for k in hit]); rest = [x for k, x in enumerate(rest) if k not in hit]; changed = True
    return groups, rest

def finish(groups, rest, bal):
    """Exact DP on leftovers if small, else pack + one greedy group."""
    if len(rest) <= B:
        g, left = zero_sum_groups([bal[i] for i in rest]); groups += [[rest[k] for k in x] for x in g]
        assert not left
    else:
        g, rest = pack_small(rest, bal); groups += g
        if len(rest) <= B:
            g, _ = zero_sum_groups([bal[i] for i in rest]); groups += [[rest[k] for k in x] for x in g]
        else: groups.append(rest)
    tr = [t for g in groups for t in clear(g, bal)]
    assert verify(bal, tr); return tr

def solve_greedy(bal, ex):
    tr = clear([i for i, v in enumerate(bal) if v], bal); assert verify(bal, tr); return tr

def solve_pack(bal, ex):
    g, rest = pair_cancel([i for i, v in enumerate(bal) if v], bal)
    return finish(g, rest, bal)

def blocks_from_graph(G, ids, bal, seed):
    """Louvain communities on G restricted to ids, recursively split to <= B."""
    out, todo = [], [list(ids)]
    while todo:
        part = todo.pop()
        if len(part) <= B: out.append(part); continue
        H = G.subgraph(part)
        comms = [list(c) for c in nx.community.louvain_communities(H, weight="weight", seed=seed, resolution=1.5)] if H.number_of_edges() else [part]
        if len(comms) == 1:  # cannot split further: chunk by balance order
            p = sorted(part, key=lambda i: bal[i]); comms = [p[k:k + B] for k in range(0, len(p), B)]
        todo.extend(comms)
    return out

def solve_blocks(bal, G, seed=0):
    groups, rest = pair_cancel([i for i, v in enumerate(bal) if v], bal)
    leftovers = []
    for blk in blocks_from_graph(G, rest, bal, seed):
        g, left = zero_sum_groups([bal[i] for i in blk])
        groups += [[blk[k] for k in x] for x in g]; leftovers += [blk[k] for k in left]
    # second pass: leftovers of all blocks are re-blocked once more
    if len(leftovers) > B:
        nxt = []
        for blk in blocks_from_graph(G, leftovers, bal, seed + 1):
            g, left = zero_sum_groups([bal[i] for i in blk])
            groups += [[blk[k] for k in x] for x in g]; nxt += [blk[k] for k in left]
        leftovers = nxt
    return finish(groups, leftovers, bal)

def coparticipation_graph(n, ex):
    G = nx.Graph(); G.add_nodes_from(range(n))
    for payer, ids, amt in ex:
        w = amt / len(ids)
        for a, b in itertools.combinations(ids, 2):
            G.add_edge(a, b, weight=G.get_edge_data(a, b, {"weight": 0})["weight"] + w)
    return G

def solve_louvain(bal, ex):
    return solve_blocks(bal, coparticipation_graph(len(bal), ex))

bal, ex, teams = gen_group(60, 0.1, rng)
for f in (solve_greedy, solve_pack, solve_louvain):
    t0 = time.time(); tr = f(bal, ex); print(f"{f.__name__:14s} transfers={len(tr):3d}  {1000*(time.time()-t0):.0f} ms")

# %% [markdown]
# ## 4. Training data: pair features → "same optimal zero-sum group?"

# %%
def pair_features(bal, ex):
    n = len(bal)
    W = np.zeros((n, n)); C = np.zeros((n, n)); P = np.zeros((n, n)); spend = np.zeros(n); cnt = np.zeros(n)
    for payer, ids, amt in ex:
        w = amt / len(ids)
        for i in ids:
            spend[i] += w; cnt[i] += 1
            if i != payer: P[payer, i] += 1
        for a, b in itertools.combinations(ids, 2):
            W[a, b] += w; W[b, a] += w; C[a, b] += 1; C[b, a] += 1
    norm = np.linalg.norm(W, axis=1) + 1e-9; cos = (W @ W) / np.outer(norm, norm)
    scale = np.mean(np.abs(bal)) + 1
    F, pairs = [], []
    for i in range(n):
        if not bal[i]: continue
        for j in range(i + 1, n):
            if not bal[j]: continue
            F.append([
                W[i, j] / (min(spend[i], spend[j]) + 1e-9),
                C[i, j] / (cnt[i] + cnt[j] - C[i, j] + 1e-9),
                cos[i, j], P[i, j] + P[j, i],
                float(np.sign(bal[i]) != np.sign(bal[j])),
                abs(bal[i] + bal[j]) / scale, abs(bal[i]) / scale, abs(bal[j]) / scale,
                float(C[i, j] > 0),
            ]); pairs.append((i, j))
    return np.array(F, dtype=np.float32), pairs

def labels_from_exact(bal, pairs):
    ids = [i for i, v in enumerate(bal) if v]
    g, _ = zero_sum_groups([bal[i] for i in ids])
    gid = {ids[k]: t for t, grp in enumerate(g) for k in grp}
    return np.array([int(gid[i] == gid[j]) for i, j in pairs], dtype=np.int8)

def build_dataset(num_groups, r):
    X, y = [], []
    while num_groups:
        n = r.randint(6, B); bal, ex, _ = gen_group(n, r.choice([0.0, 0.1, 0.2, 0.3]), r)
        if sum(1 for v in bal if v) > B: continue
        F, pairs = pair_features(bal, ex)
        if not pairs: continue
        X.append(F); y.append(labels_from_exact(bal, pairs)); num_groups -= 1
    return np.vstack(X), np.concatenate(y)

t0 = time.time()
Xtr, ytr = build_dataset(2500, random.Random(1))
Xte, yte = build_dataset(500, random.Random(2))
print(f"train pairs={len(ytr):,}  test pairs={len(yte):,}  positive rate={ytr.mean():.3f}  ({time.time()-t0:.0f}s)")

# %% [markdown]
# ## 5. Train the pair model (gradient-boosted trees)

# %%
t0 = time.time()
clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, max_leaf_nodes=31, random_state=SEED)
clf.fit(Xtr, ytr)
p = clf.predict_proba(Xte)[:, 1]
print(f"trained in {time.time()-t0:.1f}s | test ROC-AUC={roc_auc_score(yte, p):.4f}  PR-AUC={average_precision_score(yte, p):.4f}")
FEATURES = ["co_spend", "jaccard", "cosine", "pays_for", "opposite_sign", "pair_sum", "abs_i", "abs_j", "ever_shared"]

# %% [markdown]
# ### Optional: a small neural network on GPU (Colab: Runtime → GPU)

# %%
try:
    import torch, torch.nn as nn
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-6
    xt = torch.tensor((Xtr - mu) / sd, device=dev); yt = torch.tensor(ytr, dtype=torch.float32, device=dev)
    net = nn.Sequential(nn.Linear(Xtr.shape[1], 64), nn.ReLU(), nn.Linear(64, 64), nn.ReLU(), nn.Linear(64, 1)).to(dev)
    opt = torch.optim.Adam(net.parameters(), 3e-3); lossf = nn.BCEWithLogitsLoss()
    for ep in range(6):
        perm = torch.randperm(len(xt), device=dev)
        for k in range(0, len(xt), 4096):
            idx = perm[k:k + 4096]; opt.zero_grad(); l = lossf(net(xt[idx]).squeeze(1), yt[idx]); l.backward(); opt.step()
    with torch.no_grad():
        pn = torch.sigmoid(net(torch.tensor((Xte - mu) / sd, device=dev)).squeeze(1)).cpu().numpy()
    print(f"MLP on {dev}: ROC-AUC={roc_auc_score(yte, pn):.4f}  PR-AUC={average_precision_score(yte, pn):.4f}")
except ImportError:
    print("torch not installed - skipping the neural variant")

# %% [markdown]
# ## 6. LGD solver: predicted graph → blocks → exact DP

# %%
def solve_lgd(bal, ex, model=clf, thr=0.3):
    F, pairs = pair_features(bal, ex)
    G = nx.Graph(); G.add_nodes_from(range(len(bal)))
    if pairs:
        pr = model.predict_proba(F)[:, 1]
        for (i, j), q in zip(pairs, pr):
            if q >= thr: G.add_edge(i, j, weight=float(q))
    return solve_blocks(bal, G)

bal, ex, teams = gen_group(60, 0.1, rng)
print("LGD transfers:", len(solve_lgd(bal, ex)))

# %% [markdown]
# ## 7. Evaluation on large groups (never seen in training)
# `bound` = planted upper bound on the optimum when cross = 0 (each team is zero-sum on its own),
# so `transfers ≤ bound` certifies optimality-level performance.

# %%
def evaluate(sizes=(30, 60, 100, 200), crosses=(0.0, 0.1, 0.3), trials=20, seed=99):
    r = random.Random(seed); rows = []
    methods = {"greedy": solve_greedy, "pack": solve_pack, "louvain": solve_louvain, "lgd": solve_lgd}
    for n in sizes:
        for cross in crosses:
            agg = {m: [0, 0.0] for m in methods}; per = {m: [] for m in methods}
            bound_sum = 0; best_sum = 0; lb_sum = 0; gaps = []
            for _ in range(trials):
                bal, ex, teams = gen_group(n, cross, r)
                res = {}
                for m, f in methods.items():
                    t0 = time.time(); tr = f(bal, ex); dt = time.time() - t0
                    assert verify(bal, tr); res[m] = len(tr); agg[m][0] += len(tr); agg[m][1] += dt
                    per[m].append(len(tr))
                best_sum += min(res.values())
                # Lower bound: after a maximum set of s2 exact opposite pairs, every
                # other zero-sum part has >= 3 members, so Z <= (n + s2) / 3.
                nz_ids = [i for i, v in enumerate(bal) if v]
                s2 = len(pair_cancel(nz_ids, bal)[0])
                lb = len(nz_ids) - (len(nz_ids) + s2) // 3
                lb = max(lb, sum(1 for v in bal if v > 0), sum(1 for v in bal if v < 0))
                lb_sum += lb; gaps.append(res["lgd"] / lb - 1 if lb else 0.0)
                if cross == 0.0:
                    nz = sum(1 for v in bal if v)
                    zt = sum(1 for t in teams if any(bal[i] for i in t))
                    bound_sum += nz - zt
            row = {"n": n, "cross": cross}
            for m in methods:
                row[m] = round(agg[m][0] / trials, 2); row[m + "_sd"] = round(float(np.std(per[m], ddof=1)), 2)
                row[m + "_ms"] = round(1000 * agg[m][1] / trials)
            row["lgd_vs_greedy_%"] = round(100 * (agg["greedy"][0] - agg["lgd"][0]) / agg["greedy"][0], 1)
            row["lgd_gap_to_best_%"] = round(100 * (agg["lgd"][0] - best_sum) / best_sum, 2)
            row["lower_bound"] = round(lb_sum / trials, 2)
            row["lgd_gap_to_lb_%_mean"] = round(100 * float(np.mean(gaps)), 1)
            row["lgd_gap_to_lb_%_max"] = round(100 * float(np.max(gaps)), 1)
            if cross == 0.0: row["planted_bound"] = round(bound_sum / trials, 2)
            rows.append(row); print(row)
    return rows

t0 = time.time(); results = evaluate(); print(f"evaluation took {time.time()-t0:.0f}s")

# %%
try:
    import pandas as pd
    df = pd.DataFrame(results); display(df) if "display" in dir() else print(df.to_string())
except ImportError:
    pass
json.dump({"results": results, "B": B, "seed": SEED, "features": FEATURES}, open("lgd_results.json", "w"), indent=2)
print("saved lgd_results.json")
