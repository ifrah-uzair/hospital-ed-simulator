"""
Simulation engine for the Hospital Emergency Department Simulator.

This module contains NO Streamlit code, so it can be tested and reused on its own.

Model
-----
* Patients arrive at random (Poisson process: exponential gaps between arrivals).
* Each patient has an emergency level: Critical (1), Moderate (2) or Minor (3).
* All patients wait in ONE queue. When a doctor becomes free, the most urgent
  waiting patient is treated first. Patients of the same level are served
  first-come, first-served. Priority is non-preemptive: a doctor always finishes
  the current patient first.
* Treatment time is random: uniform between a minimum and a maximum per level.
* Arrivals stop at the end of the shift; patients already waiting are still treated.
* All times are in MINUTES (the arrival rate is given per HOUR).

In queueing-theory notation this is an M/G/c non-preemptive priority queue.
"""

from __future__ import annotations

from typing import Dict, Sequence, Tuple

import numpy as np
import pandas as pd
import simpy

LEVELS: Dict[int, str] = {1: "Critical", 2: "Moderate", 3: "Minor"}
LEVEL_ORDER = ["Critical", "Moderate", "Minor"]

DEFAULT_MIX: Tuple[float, float, float] = (0.10, 0.30, 0.60)
DEFAULT_RANGES: Dict[int, Tuple[float, float]] = {1: (30, 60), 2: (15, 30), 3: (5, 15)}


def traffic_intensity(rate_per_hour: float, mix: Sequence[float],
                      ranges: Dict[int, Tuple[float, float]], n_doctors: int) -> float:
    """rho = arrival rate x average treatment time / number of doctors.

    rho >= 1 means patients arrive faster than the doctors can treat them,
    so the queue keeps growing.
    """
    mean_treatment = sum(p * (ranges[level][0] + ranges[level][1]) / 2
                         for p, level in zip(mix, (1, 2, 3)))
    return (rate_per_hour / 60.0) * mean_treatment / n_doctors


def generate_patients(rate_per_hour: float, duration_min: float, mix: Sequence[float],
                      ranges: Dict[int, Tuple[float, float]], seed: int):
    """Random arrival times, emergency levels and treatment times for one shift.

    The same seed always gives the same patients, so different scenarios
    (for example 2, 3, 4 doctors) can be compared on exactly the same crowd.
    """
    rng = np.random.default_rng(seed)
    rate_per_min = rate_per_hour / 60.0
    arrivals, t = [], 0.0
    while True:
        t += rng.exponential(1.0 / rate_per_min)
        if t > duration_min:
            break
        arrivals.append(t)
    n = len(arrivals)
    levels = rng.choice([1, 2, 3], size=n, p=list(mix))
    low = np.array([ranges[int(level)][0] for level in levels], dtype=float)
    high = np.array([ranges[int(level)][1] for level in levels], dtype=float)
    services = rng.uniform(low, high) if n else np.array([])
    return np.array(arrivals), levels, services


def simulate(arrivals, levels, services, n_doctors: int, duration_min: float) -> dict:
    """Run one discrete-event simulation with SimPy and return the results.

    Returns a dict with:
      patients  - DataFrame, one row per treated patient
      queue     - DataFrame, queue length every time it changes
      doctors   - DataFrame, statistics per doctor
      summary   - dict of overall statistics
      end_time  - when the simulation ended (minutes)
    """
    env = simpy.Environment()
    doctors = simpy.PriorityResource(env, capacity=n_doctors)
    free_ids = list(range(1, n_doctors + 1))      # which doctor is free right now
    busy = {d: 0.0 for d in free_ids}
    treated = {d: 0 for d in free_ids}
    records = []
    queue_log = [(0.0, 0)]                        # (time, queue length) whenever it changes

    def patient(pid, level, treat_time):
        arrive = env.now
        priority = int(level)                     # 1 = Critical (first) ... 3 = Minor (last)
        with doctors.request(priority=priority) as req:
            queue_log.append((env.now, len(doctors.queue)))   # joined the queue
            yield req                                          # wait for a free doctor
            doc = free_ids.pop(0)
            start = env.now
            queue_log.append((env.now, len(doctors.queue)))   # left the queue
            yield env.timeout(treat_time)                      # treatment
            end = env.now
            busy[doc] += treat_time
            treated[doc] += 1
            records.append({
                "Patient": pid,
                "Emergency level": LEVELS[int(level)],
                "Doctor": doc,
                "Arrival (min)": arrive,
                "Treatment start (min)": start,
                "Treatment end (min)": end,
                "Waiting time (min)": start - arrive,
                "Treatment time (min)": treat_time,
                "Time in system (min)": end - arrive,
            })
            free_ids.append(doc)
            free_ids.sort()

    def arrival_process():
        previous = 0.0
        for i, (a, level, s) in enumerate(zip(arrivals, levels, services), start=1):
            yield env.timeout(a - previous)
            previous = a
            env.process(patient(i, level, s))

    env.process(arrival_process())
    env.run()                                     # run until everyone is treated

    end_time = max(env.now, duration_min)
    patients = pd.DataFrame(records)
    if not patients.empty:
        patients = patients.sort_values("Patient").reset_index(drop=True)

    q = pd.DataFrame(queue_log, columns=["Time (min)", "Queue length"])
    q = pd.concat([q, pd.DataFrame([{"Time (min)": end_time, "Queue length": 0}])], ignore_index=True)
    gaps = q["Time (min)"].diff().shift(-1).fillna(0.0)
    avg_queue = float((q["Queue length"] * gaps).sum() / end_time) if end_time > 0 else 0.0

    doctor_df = pd.DataFrame({
        "Doctor": [f"Doctor {d}" for d in busy],
        "Patients treated": [treated[d] for d in busy],
        "Busy time (min)": [busy[d] for d in busy],
        "Utilization (%)": [100.0 * busy[d] / end_time for d in busy],
    })

    summary = {"Patients treated": 0.0, "Avg waiting time (min)": 0.0, "Max waiting time (min)": 0.0,
               "Avg wait - Critical (min)": np.nan, "Avg wait - Moderate (min)": np.nan,
               "Avg wait - Minor (min)": np.nan,
               "Avg queue length": avg_queue, "Max queue length": float(q["Queue length"].max()),
               "Doctor utilization (%)": float(doctor_df["Utilization (%)"].mean()),
               "Finish time (min)": float(env.now)}
    if not patients.empty:
        w = patients["Waiting time (min)"]
        by_level = patients.groupby("Emergency level")["Waiting time (min)"].mean()
        summary.update({
            "Patients treated": float(len(patients)),
            "Avg waiting time (min)": float(w.mean()),
            "Max waiting time (min)": float(w.max()),
            "Avg wait - Critical (min)": float(by_level.get("Critical", np.nan)),
            "Avg wait - Moderate (min)": float(by_level.get("Moderate", np.nan)),
            "Avg wait - Minor (min)": float(by_level.get("Minor", np.nan)),
        })
    return {"patients": patients, "queue": q, "doctors": doctor_df,
            "summary": summary, "end_time": end_time}


def run_comparison(rate_per_hour: float, duration_min: float, mix: Sequence[float],
                   ranges: Dict[int, Tuple[float, float]], seed: int,
                   doctor_options: Sequence[int], reps: int) -> pd.DataFrame:
    """Compare different numbers of doctors.

    Every number of doctors is run on the SAME random patients (same seed for the
    same repetition), and each scenario is repeated `reps` times with new random
    patients; the results are averaged.
    """
    rows = []
    for d in doctor_options:
        for r in range(reps):
            arr, lv, srv = generate_patients(rate_per_hour, duration_min, mix, ranges, seed + r)
            res = simulate(arr, lv, srv, d, duration_min)
            rows.append({"Doctors": d, "Replication": r + 1, **res["summary"]})
    runs = pd.DataFrame(rows)
    return runs.drop(columns="Replication").groupby("Doctors").mean().reset_index()
