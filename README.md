# 🏥 Hospital Emergency Department Simulator

A simulation of a hospital emergency department, built with **Python, SimPy and Streamlit**.

Patients arrive at random. Each patient has an emergency level (Critical, Moderate or Minor), waits in a queue, and is treated by a doctor. When a doctor becomes free, the **most urgent patient is treated first**. You can change the number of doctors, how fast patients arrive and more, and see how the waiting time changes.

This is a project for the **Modeling and Simulation** course.

## Screenshots

### Live simulation
![Live simulation](docs/live-simulation.png)

### Results
![Results](docs/results.png)

### Scenario comparison
![Scenario comparison](docs/comparison.png)

## What it can do

- **Live simulation:** watch the shift as it happens. Doctors turn busy or free, the waiting room fills up and empties, and the queue graph grows. You can pause at any time with the slider.
- **Priority queue:** Critical patients go first, then Moderate, then Minor. Patients of the same level are served in the order they arrived.
- **Easy to configure:** number of doctors, shift length, arrival rate, patient mix, treatment times and random seed.
- **Results:** average and maximum waiting time (overall and for each emergency level), queue length, doctor utilization and patients treated per doctor.
- **Scenario comparison:** compare, for example, 2, 3, 4 and 5 doctors on the same patients, repeated several times and averaged.
- **Traffic intensity (ρ):** shows before you run whether the doctors can keep up.
- **Export:** download the patient records and the comparison table as CSV files.

## How to run it

Tested with **Python 3.12 and 3.14**.

```bash
git clone https://github.com/ifrah-uzair/hospital-ed-simulator.git
cd hospital-ed-simulator

python -m venv env
# Windows (PowerShell):  .\env\Scripts\Activate.ps1
# macOS / Linux:         source env/bin/activate

pip install -r requirements.txt
python -m streamlit run app.py
```

The dashboard opens in your browser at `http://localhost:8501`. Set the values in the sidebar and press **Run Simulation**, then open the **Live simulation** tab and press **Play**.

## A simple explanation of how it works

1. Patients arrive at random times. On average, a fixed number of patients arrive every hour.
2. Each patient gets an emergency level at random (by default 10% Critical, 30% Moderate, 60% Minor).
3. Each patient needs a random amount of treatment time. Critical patients take the longest, Minor patients the shortest.
4. Everyone waits in one queue. As soon as a doctor is free, the most urgent waiting patient goes to that doctor. A doctor always finishes the current patient first.
5. When the shift ends, no new patients arrive, but the patients already waiting are still treated.
6. The program records every patient's waiting time and every doctor's busy time, and then shows the results.

**Traffic intensity (ρ)** = (patients per minute × average treatment time) ÷ number of doctors.
If ρ is below 1, the doctors can keep up. If ρ is 1 or more, patients arrive faster than they can be treated, and the queue keeps growing.

**Fair comparison:** when comparing different numbers of doctors, every scenario uses exactly the same random patients. Each scenario is also repeated several times with new random patients, and the results are averaged, so one lucky or unlucky day does not decide the result.

**Live simulation:** the finished simulation is replayed over time, so every frame shows what happened in the simulation at that moment.

For those who know queueing theory: the model is an M/G/c non-preemptive priority queue.

## Default settings

| Part | Default |
|---|---|
| Doctors | 3 |
| Shift length | 8 hours |
| Arrival rate | 7 patients per hour (random, Poisson) |
| Patient mix | 10% Critical, 30% Moderate, 60% Minor |
| Treatment time | Critical 30–60 min, Moderate 15–30 min, Minor 5–15 min (random) |

## Project files

```
hospital-ed-simulator/
├── app.py                  # The dashboard (Streamlit)
├── simulation.py           # The simulation itself (SimPy)
├── tests/
│   └── test_simulation.py  # Automated tests
├── .streamlit/
│   └── config.toml         # Dark theme
├── requirements.txt
├── pytest.ini
├── LICENSE
└── README.md
```

`simulation.py` has no dashboard code, so it can be used and tested on its own.

## Tests

```bash
pip install pytest
python -m pytest
```

The tests check, among other things, that every patient is treated, that a doctor never treats two patients at the same time, that the priority rule is followed, that more doctors give shorter waits, and that the same random seed gives the same patients.

## Built with

Python · [SimPy](https://simpy.readthedocs.io/) · [Streamlit](https://streamlit.io/) · NumPy · Pandas · Plotly

## License

MIT. See the [LICENSE](LICENSE) file.

## Author

**Ifrah** · [github.com/ifrah-uzair](https://github.com/ifrah-uzair)