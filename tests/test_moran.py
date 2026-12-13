"""Moran's I / EB tests. Synthetic data; esda used ONLY here, as a reference."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import county_stats as cs  # noqa: E402

esda = pytest.importorskip("esda")
libpysal = pytest.importorskip("libpysal")
from esda.smoothing import Empirical_Bayes  # noqa: E402


def lattice(k):
    """k x k rook-plus-diagonal (queen) lattice as an adjacency dict."""
    adj = {}
    for r in range(k):
        for c in range(k):
            nb = [f"{rr}_{cc}" for rr in range(r - 1, r + 2) for cc in range(c - 1, c + 2)
                  if (rr, cc) != (r, c) and 0 <= rr < k and 0 <= cc < k]
            adj[f"{r}_{c}"] = nb
    return adj


def esda_moran(values, ids, adj, perms=999):
    keep = set(ids)
    w = libpysal.weights.W({u: [v for v in adj[u] if v in keep] for u in ids}, silence_warnings=True)
    w.transform = "r"
    # esda orders by w.id_order; align values to it
    order = {u: i for i, u in enumerate(ids)}
    y = np.asarray(values)[[order[u] for u in w.id_order]]
    return esda.moran.Moran(y, w, permutations=perms)


@pytest.fixture(scope="module")
def data():
    return cs.load_county_data()


# ---------------- known patterns ----------------

def test_positive_pattern_gives_positive_I_small_p():
    k = 12
    adj = lattice(k)
    ids = list(adj)
    vals = np.array([int(u.split("_")[1]) for u in ids], dtype=float)  # east-west gradient
    w = cs.Weights(ids, adj)
    r = cs.moran(vals, w)
    assert r["I"] > 0.5
    assert r["p_sim"] == pytest.approx(1 / 1000)
    assert r["z_sim"] > 5


def test_shuffled_values_near_expected():
    k = 15
    adj = lattice(k)
    ids = list(adj)
    rng = np.random.default_rng(0)
    vals = rng.normal(size=len(ids))
    r = cs.moran(vals, cs.Weights(ids, adj))
    assert abs(r["I"] - r["EI"]) < 0.08
    assert r["p_sim"] > 0.05


# ---------------- agreement with esda ----------------

@pytest.mark.parametrize("seed", [1, 2, 3])
def test_matches_esda_on_lattice(seed):
    adj = lattice(10)
    ids = list(adj)
    rng = np.random.default_rng(seed)
    vals = rng.gamma(2.0, size=len(ids)) + np.array([int(u.split("_")[0]) for u in ids]) * 0.3
    ours = cs.moran(vals, cs.Weights(ids, adj), permutations=999,
                    rng=np.random.RandomState(seed))
    np.random.seed(seed)
    ref = esda_moran(vals, ids, adj)
    assert ours["I"] == pytest.approx(ref.I, abs=1e-12)
    assert ours["EI"] == pytest.approx(ref.EI, abs=1e-12)
    assert ours["z_sim"] == pytest.approx(ref.z_sim, abs=1e-9)
    assert ours["p_sim"] == ref.p_sim
    # sanity: permutation SE close to esda's analytic randomization SE
    assert ours["sims_sd"] == pytest.approx(ref.seI_rand, rel=0.1)


@pytest.mark.parametrize("seed", [12345, 7, 2024])
def test_exact_permutation_match_with_esda(data, seed):
    """Same permutation sequence on both sides -> I, z and p must agree exactly.

    esda draws from numpy's legacy global RNG; we pass an identically seeded
    RandomState. Real Texas adjacency, EB-smoothed synthetic Poisson rates.
    """
    tx = data["meta"].FIPS[data["meta"].STATE_FIPS == "48"].tolist()
    pop = data["pop"].loc[tx, "POP2020"].values.astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.poisson(1.2e-4 * np.exp(np.linspace(-0.6, 0.6, len(tx))) * pop).astype(float)
    eb, _ = cs.eb_smooth(counts, pop)
    vals = eb * 1e5
    ours = cs.moran(vals, cs.Weights(tx, data["adj"]), permutations=999,
                    rng=np.random.RandomState(seed))
    np.random.seed(seed)
    ref = esda_moran(vals, tx, data["adj"], perms=999)
    np.testing.assert_allclose(ours["sims"], ref.sim, rtol=0, atol=1e-12)
    assert ours["I"] == pytest.approx(ref.I, abs=1e-12)
    assert ours["z_sim"] == pytest.approx(ref.z_sim, abs=1e-9)
    assert ours["p_sim"] == ref.p_sim            # exact: same integer count
    assert ours["sims_mean"] == pytest.approx(ref.EI_sim, abs=1e-12)
    assert ours["sims_sd"] == pytest.approx(ref.seI_sim, abs=1e-12)


def test_matches_esda_on_real_counties(data):
    """Real queen adjacency for Texas counties + synthetic Poisson counts."""
    tx = data["meta"].FIPS[data["meta"].STATE_FIPS == "48"].tolist()
    pop = data["pop"].loc[tx, "POP2020"].values.astype(float)
    rng = np.random.default_rng(7)
    lam = 1.2e-4 * np.exp(np.linspace(-0.5, 0.5, len(tx)))
    counts = rng.poisson(lam * pop).astype(float)
    eb, _ = cs.eb_smooth(counts, pop)
    ref_eb = Empirical_Bayes(counts.reshape(-1, 1), pop.reshape(-1, 1)).r.ravel()
    np.testing.assert_allclose(eb, ref_eb, rtol=1e-12)
    w = cs.Weights(tx, data["adj"])
    assert w.islands() == []
    ours = cs.moran(eb * 1e5, w, rng=np.random.RandomState(7))
    np.random.seed(7)
    ref = esda_moran(eb * 1e5, tx, data["adj"])
    assert ours["I"] == pytest.approx(ref.I, abs=1e-12)
    assert ours["z_sim"] == pytest.approx(ref.z_sim, abs=1e-9)
    assert ours["p_sim"] == ref.p_sim


def test_eb_matches_esda_random(data):
    # real extra-Poisson variation between units -> positive variance estimate
    rng = np.random.default_rng(11)
    n = rng.integers(50, 2_000_000, size=300).astype(float)
    y = rng.poisson(1e-4 * rng.gamma(4.0, 0.25, size=300) * n).astype(float)
    ours, info = cs.eb_smooth(y, n)
    assert info["between_variance"] > 0
    ref = Empirical_Bayes(y.reshape(-1, 1), n.reshape(-1, 1)).r.ravel()
    np.testing.assert_allclose(ours, ref, rtol=1e-12)


def test_eb_negative_variance_clamped_unlike_esda():
    """Deliberate difference: esda lets the variance estimate go negative,
    which gives weights outside [0, 1] (rates flipped across or pushed past the
    mean; e.g. weights -4.7 and 11 for this input). We clamp
    it to 0 (Marshall 1991; Bailey and Gatrell), so every unit gets the mean."""
    n = np.array([1000.0, 2000.0, 3000.0, 4000.0, 5000.0])
    y = np.array([1.0, 2.0, 3.0, 4.0, 5.0])      # identical raw rates: no extra variation
    y[0] = 2.0                                   # small wobble, still below Poisson noise
    ours, info = cs.eb_smooth(y, n)
    assert info["between_variance"] == 0
    assert np.allclose(ours, info["global_rate"])
    ref = Empirical_Bayes(y.reshape(-1, 1), n.reshape(-1, 1)).r.ravel()
    raw = y / n
    m = info["global_rate"]
    lo, hi = np.minimum(raw, m), np.maximum(raw, m)
    eps = 1e-15
    # a valid shrinkage estimate always lies between the raw rate and the mean
    assert np.all((ours >= lo - eps) & (ours <= hi + eps))
    assert np.any((ref < lo - eps) | (ref > hi + eps))  # esda's does not


def test_eb_shrinks_small_counties_more():
    n = np.array([100.0, 1e6, 1e6, 1e6])
    y = np.array([5.0, 100.0, 120.0, 80.0])  # tiny county has an extreme raw rate
    eb, info = cs.eb_smooth(y, n)
    raw = y / n
    m = info["global_rate"]
    assert abs(eb[0] - m) < 0.10 * abs(raw[0] - m)  # pulled at least 90% of the way in
    assert abs(eb[1] - raw[1]) < abs(eb[0] - raw[0])


# ---------------- reproducibility ----------------

def test_same_seed_identical_different_seed_changes_p():
    adj = lattice(8)
    ids = list(adj)
    rng = np.random.default_rng(5)
    vals = rng.normal(size=len(ids)) + 0.25 * np.array([int(u.split("_")[0]) for u in ids])
    w = cs.Weights(ids, adj)
    a = cs.moran(vals, w, seed=12345)
    b = cs.moran(vals, w, seed=12345)
    c = cs.moran(vals, w, seed=54321)
    np.testing.assert_array_equal(a.pop("sims"), b.pop("sims"))
    c.pop("sims")
    assert a == b
    assert c["I"] == a["I"]
    assert c["p_sim"] != a["p_sim"] or c["z_sim"] != a["z_sim"]
    assert abs(c["p_sim"] - a["p_sim"]) < 0.05


# ---------------- edge cases: core functions ----------------

def test_single_or_two_units_rejected():
    adj = {"a": ["b"], "b": ["a"]}
    with pytest.raises(ValueError):
        cs.moran([1.0, 2.0], cs.Weights(["a", "b"], adj))


def test_constant_values_rejected():
    adj = lattice(4)
    with pytest.raises(ValueError, match="identical"):
        cs.moran(np.ones(16), cs.Weights(list(adj), adj))


def test_nan_values_rejected():
    adj = lattice(4)
    v = np.arange(16.0); v[3] = np.nan
    with pytest.raises(ValueError, match="NaN"):
        cs.moran(v, cs.Weights(list(adj), adj))


def test_islands_rejected_in_core():
    adj = lattice(3); adj["iso"] = []
    with pytest.raises(ValueError, match="islands"):
        cs.moran(np.arange(10.0), cs.Weights(list(adj), adj))


def test_eb_rejects_zero_population():
    with pytest.raises(ValueError, match="positive"):
        cs.eb_smooth([1.0, 2.0], [0.0, 100.0])


def test_eb_all_zero_counts_is_flat():
    eb, info = cs.eb_smooth(np.zeros(5), np.full(5, 1000.0))
    assert np.all(eb == 0) and info["global_rate"] == 0


# ---------------- edge cases: full pipeline on real units ----------------

def crash_rows(fips_list, year=2020):
    return pd.DataFrame({"STATE": [float(f[:2]) for f in fips_list],
                         "COUNTY": [float(f[2:]) for f in fips_list],
                         "YEAR": [year] * len(fips_list)})


def test_pipeline_empty_selection_refused(data):
    r = cs.run_moran_test(crash_rows([]), data, [2020])
    assert r["refused"] and "0 crashes" in r["refused"] and "I" not in r


def test_pipeline_below_crash_threshold_refused(data):
    units = data["meta"].FIPS.tolist()[:60]
    r = cs.run_moran_test(crash_rows(units), data, [2020])  # 60 crashes, 60 counties
    assert r["refused"] and "60 crashes" in r["refused"] and "I" not in r


def test_pipeline_below_county_threshold_refused(data):
    units = data["meta"].FIPS[data["meta"].STATE_FIPS == "06"].tolist()[:10]
    r = cs.run_moran_test(crash_rows(units * 20), data, [2020])  # 200 crashes, 10 counties
    assert r["refused"] and "10 counties" in r["refused"] and "I" not in r


def test_pipeline_single_county_refused(data):
    r = cs.run_moran_test(crash_rows(["06037"] * 500), data, [2020])
    assert r["refused"] and "1 counties" in r["refused"]


def test_pipeline_runs_and_reports_drops(data):
    meta = data["meta"]
    rng = np.random.default_rng(3)
    pop = data["pop"]["POP2020"]
    # Poisson crashes with an east/west gradient via state FIPS, plus junk codes
    lam = 1.5e-4 * pop * np.where(meta.set_index("FIPS").STATE_FIPS.astype(int) < 30, 1.6, 0.7)
    n = rng.poisson(lam.values)
    fips = np.repeat(pop.index.values, n).tolist()
    fips += ["06999"] * 7 + ["02232"] * 2 + ["15001"] * 3   # unknown, split, island
    r = cs.run_moran_test(crash_rows(fips), data, [2020])
    assert r["refused"] is None
    assert r["drop_by_category"]["unknown_county"] == 7
    assert r["drop_by_category"]["split_code"] == 2
    assert "15001" in r["dropped_units"]["no neighbors (island)"]
    assert r["n_units"] + r["n_units_dropped"] == len(meta)
    assert r["I"] > 0.1 and r["p_sim"] <= 0.01
    assert r["crashes_used"] + r["crashes_in_dropped_units"] + 9 == r["crashes_selected"]
    # per-county detail: every dropped county, with its exact crash count
    from collections import Counter
    n_in = Counter(fips)
    det = r["dropped_county_detail"]
    assert len(det) == r["n_units_dropped"]
    assert sum(d["crashes"] for d in det) == r["crashes_in_dropped_units"]
    for d in det:
        assert d["crashes"] == n_in[d["FIPS"]], d
        assert d["NAME"] == meta.set_index("FIPS").NAME[d["FIPS"]]
        assert d["reason"] == "no neighbors (island)" and d["STATE_FIPS"] == d["FIPS"][:2]
    hi = {d["FIPS"]: d for d in det}["15001"]
    assert hi["NAME"] == "Hawaii" and hi["crashes"] == n_in["15001"] >= 3
    assert [d["crashes"] for d in det] == sorted((d["crashes"] for d in det), reverse=True)
    # Hawaii keeps Maui and Kalawao (neighbors of each other): no state fully dropped
    assert r["states_fully_dropped"] == []
    sc = r["scatter"]
    assert len(sc) == r["n_units"] and np.isfinite(sc[["rate", "lag"]].values).all()
    # slope of lag on rate equals I for row-standardized weights
    x = sc.rate - sc.rate.mean()
    slope = float((x * (sc.lag - sc.lag.mean())).sum() / (x * x).sum())
    assert slope == pytest.approx(r["I"], rel=1e-9)


def test_pipeline_state_filter_restricts_units(data):
    tx = data["meta"].FIPS[data["meta"].STATE_FIPS == "48"].tolist()
    rows = crash_rows(tx * 3 + ["06037"] * 5)
    r = cs.run_moran_test(rows, data, [2020], state_fips="48")
    assert r["n_units"] == len(tx)
    assert r["drop_by_category"]["outside_selected_state"] == 5


def test_pipeline_ct_only_excluded_years_drops_ct_units(data):
    ct = data["meta"].FIPS[data["meta"].STATE_FIPS == "09"].tolist()
    rows = crash_rows(data["meta"].FIPS.tolist() * 2, year=2022)
    r = cs.run_moran_test(rows, data, [2022], ct_years={2022})
    assert sorted(r["dropped_units"]["no population for selected years"]) == sorted(ct)
    assert r["drop_by_category"]["ct_year_excluded"] == 2 * len(ct)
    # every Connecticut county dropped -> the state is reported as fully dropped
    assert r["states_fully_dropped"] == ["09"]
    ct_det = [d for d in r["dropped_county_detail"] if d["STATE_FIPS"] == "09"]
    assert sorted(d["FIPS"] for d in ct_det) == sorted(ct)
    assert all(d["reason"] == "no population for selected years" for d in ct_det)
    # their crashes were already excluded at assignment, so 0 crashes each here
    assert all(d["crashes"] == 0 for d in ct_det)
    assert r["crashes_in_dropped_units"] == sum(d["crashes"] for d in r["dropped_county_detail"])


def test_pipeline_state_filter_detail_and_partial_state(data):
    """State filter on Hawaii: 3 island counties dropped with counts; state NOT fully dropped."""
    hi = data["meta"].FIPS[data["meta"].STATE_FIPS == "15"].tolist()
    rows = crash_rows(["15003"] * 9 + ["15001"] * 4 + ["15009"] * 2 + ["06037"] * 3)
    r = cs.run_moran_test(rows, data, [2020], state_fips="15")
    assert r["refused"]                                    # too small, but detail is still reported
    det = {d["FIPS"]: d for d in r["dropped_county_detail"]}
    assert set(det) == {"15001", "15003", "15007"} and set(det) < set(hi)
    assert (det["15003"]["crashes"], det["15001"]["crashes"], det["15007"]["crashes"]) == (9, 4, 0)
    assert det["15003"]["NAME"] == "Honolulu"
    assert r["crashes_in_dropped_units"] == 13
    assert r["drop_by_category"]["outside_selected_state"] == 3   # the 06037 rows
    assert r["states_fully_dropped"] == []
