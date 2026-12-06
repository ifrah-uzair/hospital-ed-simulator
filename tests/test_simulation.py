"""Tests for the simulation engine. Run with:  python -m pytest"""

import numpy as np
import pytest

from simulation import (DEFAULT_MIX, DEFAULT_RANGES, generate_patients, run_comparison,
                        simulate, traffic_intensity)

RATE, SHIFT = 7.0, 480  # patients per hour, minutes


def run(doctors=3, rate=RATE, duration=SHIFT, seed=42):
    arr, lv, srv = generate_patients(rate, duration, DEFAULT_MIX, DEFAULT_RANGES, seed)
    return arr, lv, srv, simulate(arr, lv, srv, doctors, duration)


def test_same_seed_gives_same_patients():
    a1, l1, s1 = generate_patients(RATE, SHIFT, DEFAULT_MIX, DEFAULT_RANGES, 7)
    a2, l2, s2 = generate_patients(RATE, SHIFT, DEFAULT_MIX, DEFAULT_RANGES, 7)
    assert np.array_equal(a1, a2) and np.array_equal(l1, l2) and np.array_equal(s1, s2)


def test_different_seed_gives_different_patients():
    a1, _, _ = generate_patients(RATE, SHIFT, DEFAULT_MIX, DEFAULT_RANGES, 1)
    a2, _, _ = generate_patients(RATE, SHIFT, DEFAULT_MIX, DEFAULT_RANGES, 2)
    assert not np.array_equal(a1, a2)


def test_every_arriving_patient_is_treated():
    arr, _, _, res = run()
    assert len(res["patients"]) == len(arr)


def test_times_are_consistent():
    _, _, _, res = run()
    p = res["patients"]
    assert (p["Waiting time (min)"] >= -1e-9).all()
    assert np.allclose(p["Treatment end (min)"] - p["Treatment start (min)"], p["Treatment time (min)"])
    assert np.allclose(p["Treatment start (min)"] - p["Arrival (min)"], p["Waiting time (min)"])


def test_a_doctor_never_treats_two_patients_at_once():
    _, _, _, res = run(doctors=2)
    p = res["patients"]
    for _, group in p.groupby("Doctor"):
        g = group.sort_values("Treatment start (min)")
        starts = g["Treatment start (min)"].to_numpy()[1:]
        ends = g["Treatment end (min)"].to_numpy()[:-1]
        assert (starts >= ends - 1e-9).all()


def test_priority_rule_is_respected():
    """When a patient starts treatment, nobody more urgent (or equally urgent but
    earlier) may be waiting at that moment."""
    _, _, _, res = run(doctors=2, rate=9.0)
    p = res["patients"]
    rank = {"Critical": 1, "Moderate": 2, "Minor": 3}
    rows = [(rank[r["Emergency level"]], r["Arrival (min)"], r["Treatment start (min)"])
            for _, r in p.iterrows()]
    for lvl_i, arr_i, start_i in rows:
        for lvl_j, arr_j, start_j in rows:
            was_waiting = arr_j <= start_i + 1e-9 and start_j > start_i + 1e-9
            if was_waiting:
                assert (lvl_i, arr_i) <= (lvl_j, arr_j)


def test_more_doctors_means_shorter_waits():
    waits = [run(doctors=d)[3]["summary"]["Avg waiting time (min)"] for d in (1, 2, 4)]
    assert waits[0] > waits[1] > waits[2]


def test_critical_patients_wait_less_than_minor_when_busy():
    s = run(doctors=2, rate=9.0)[3]["summary"]
    assert s["Avg wait - Critical (min)"] < s["Avg wait - Minor (min)"]


def test_utilization_matches_traffic_intensity_when_stable():
    # Long run with a stable system: utilization should be close to rho.
    duration = 60 * 400
    rho = traffic_intensity(RATE, DEFAULT_MIX, DEFAULT_RANGES, 4)
    res = run(doctors=4, duration=duration)[3]
    assert res["summary"]["Doctor utilization (%)"] / 100 == pytest.approx(rho, abs=0.04)


def test_traffic_intensity_formula():
    # 7/60 patients per minute x 17.25 minutes / 3 doctors
    assert traffic_intensity(7, DEFAULT_MIX, DEFAULT_RANGES, 3) == pytest.approx(0.67, abs=0.005)


def test_known_result_for_default_settings():
    """Regression test: default settings with seed 42 (as shown in the dashboard)."""
    s = run()[3]["summary"]
    assert s["Patients treated"] == 63
    assert s["Avg waiting time (min)"] == pytest.approx(10.9, abs=0.05)
    assert s["Doctor utilization (%)"] == pytest.approx(78.7, abs=0.05)


def test_empty_shift_does_not_crash():
    res = simulate(np.array([]), np.array([]), np.array([]), 2, 60)
    assert res["patients"].empty and res["summary"]["Patients treated"] == 0


def test_comparison_has_one_row_per_scenario():
    comp = run_comparison(RATE, SHIFT, DEFAULT_MIX, DEFAULT_RANGES, 42, [2, 3, 4], 2)
    assert list(comp["Doctors"]) == [2, 3, 4]
    assert comp["Avg waiting time (min)"].is_monotonic_decreasing
