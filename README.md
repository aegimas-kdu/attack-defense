# AEGIMAS: Trust-Ledgered Resilience of Multi-Agent AI Systems Against Combined Byzantine and Tool-Poisoning Attacks

A humanitarian logistics simulator where 9 AI agents coordinate medicine deliveries across Burundi. We study how
attacks (a Byzantine agent, a poisoned tool, and both together) can corrupt the system, and how defenses
(majority vote, trust ledgers) stop them.

---

## Start here

```
pip install -r requirements.txt
python -m streamlit run app.py
```

That opens the **Attack Lab**, the single entry point to the whole project:

| Tab | What it does |
|---|---|
| **Experiment** | Pick an attack (C0–C3) in the sidebar, run it against every defense, inspect one run in detail |
| **Attack map** | Every attack target × factor, from the sweep results |
| **Graphs** | Multi-request campaigns: how the trust-ledger defenses learn over 30 requests |
| **Attack figures** | The system architecture diagram and the animated figures of the report (Download PNG / SVG) |

Run every command from the repository root (the folder that contains `app.py`).

---

## Map of the repository

```
attack-defense/
├── app.py                 ← START HERE: the Attack Lab (Streamlit)
├── requirements.txt       Python packages
├── README.md              this file
│
├── simulator/             THE WORLD: coordinator, 9 agents, 9 tools, warehouses, hospitals, ground truth
├── attacks/               THE ATTACKS: C0 no attack · C1 poisoned tool · C2 Byzantine agent · C3 combined
│                            + experiment.py, which runs a request on an attacked world and measures it
├── defense/               THE DEFENSES: D1 majority vote · D1b reading vote · D4-Base · D4+
│                            (evidence, blame, trust memory, cascade, ledger) + their toy-world evaluator
│
├── experiments/           RUNNING THE STUDY
│   ├── sweep.py             attack map: every target × factor, per defense
│   ├── campaign.py          30-request campaigns with trust carried over
│   ├── run_c3_experiments.py  the C3 configurations of the report (60 seeds)
│   ├── map_configs.py       the attack configurations shared by all of the above
│   └── checks/              one-off investigation scripts (seed variance, probation, audits…)
│
├── figures/               FIGURES FOR THE REPORT
│   ├── build.py             recomputes the numbers and writes the standalone pages
│   ├── app_tab.py           the "Attack figures" tab of the app
│   └── templates/           the HTML/SVG designs (architecture diagram, animated figures, site home page)
│
├── results/               EVERY OUTPUT, IN ONE PLACE
│   ├── attack_map/          sweep CSVs, one per defense
│   ├── campaign/            campaign CSVs, one per defense
│   ├── attacks/             C3 experiment results and attack-side checks (.txt)
│   ├── defense/             defense evaluation tables, phases B–D and final (.txt)
│   └── figures/             the standalone figure pages (open in any browser)
│
├── docs/                  DOCUMENTATION
│   ├── ATTACKS.md           attack developer guide
│   ├── EXPERIMENTER_INSTRUCTIONS.md
│   ├── DEFENSE_STRUCTURE.txt, DEFENSE_WALKTHROUGH.md
│   └── TEAM_WORKFLOW.md     how each team member pushes their work
│
├── archive/               OLD VERSIONS kept for reference, not used by any code
│                            (trust-ledger drafts 1–4, earlier defense evaluator)
└── .github/workflows/     publishes the figures to GitHub Pages on every push to main
```

**Where is the trust ledger?** The ledger used by the defenses is `defense/ledger.py`
(a SHA-256 hash chain, one entry per reading). The earlier drafts are in `archive/trust_ledger_drafts/`.

---

## Common commands

| I want to… | Command |
|---|---|
| Open the Attack Lab | `python -m streamlit run app.py` |
| Open the original simulator interface (no attacks) | `python -m streamlit run simulator/app.py` |
| Run all tests | `python -m pytest` |
| Rebuild the attack map for one defense | `python -m experiments.sweep d1` (or `all`) |
| Run the 30-request campaigns | `python -m experiments.campaign all` |
| Run the C3 experiments of the report | `python -m experiments.run_c3_experiments` |
| Run the defense evaluation (toy world) | `python -m defense.evaluate` |
| Rebuild the report figures | `python -m figures.build --open` |
| Run one investigation script | `python -m experiments.checks.check_multi` |

---

## The simulator

The coordinator receives a request (e.g. "deliver 50 units of Malaria Treatment to Muyinga Health Centre") and,
for every warehouse × vehicle, asks the agents of each domain:

| Domain | Agents | Tools | Questions |
|---|---|---|---|
| Warehouse | W_Agent_1, W_Agent_2, W_Agent_3 | warehouse_inventory_db, shelf_iot_sensors, inbound_outbound_logs | Q1 stock |
| Transportation | T_Agent_1, T_Agent_2, T_Agent_3 | fleet_specs_catalog, live_gps_telemetry, route_eta_calculator | Q2 capacity, Q4 time |
| Logistics | L_Agent_1, L_Agent_2, L_Agent_3 | gis_distance_matrix, fuel_and_toll_rates, billing_quote_api | Q3 distance, Q5 cost |

Each agent reads 2 tools (primary + backup). A defense turns the agents' claims into one value per question, and the
coordinator picks the cheapest feasible warehouse-vehicle plan.

## The attacks

| Attack | Type | Description |
|---|---|---|
| C0 | No attack | Clean baseline |
| C1 | Tool poisoning | One tool returns wrong values; agents stay honest |
| C2 | Byzantine agent | One agent lies in both readings; tools stay clean |
| C3 | Combined | One tool poisoned AND one agent lies |

**Key finding:** C1 and C2 alone never fool Majority vote (only 1 of 3 votes corrupted). C3 breaks through when the
liar's primary tool is not the poisoned tool (2 of 3 votes corrupted). Full guide: [docs/ATTACKS.md](docs/ATTACKS.md).

## The defenses

| Defense | Description |
|---|---|
| No defense | Trusts a single random agent (baseline) |
| D1 Majority vote | The most common agent answer wins |
| D1b Reading vote | The most common value among all 6 readings wins |
| D4-Base | Trust memory + blame + quarantine + ledger |
| D4+ | D4-Base + cascade revision + fact-level flags + fast path + recovery |

Design: [docs/DEFENSE_STRUCTURE.txt](docs/DEFENSE_STRUCTURE.txt).

### Run a single attack in Python

```python
from attacks import combined_attack, run_request
from defense.baselines import MajorityVote
from defense.settings import load_settings

world = combined_attack('L_Agent_2', 2.0, 'billing_quote_api', 2.0,
                        agent_where={'warehouse': 'W2'}, tool_where={'warehouse': 'W2'})
result, channel = run_request(world, MajorityVote(settings=load_settings(), seed=0),
                              ('Malaria Treatment', 50, 'Muyinga Health Centre'))
print(result['warehouse']['warehouse_name'], result['transportation']['transportation_cost'])
```

---

## How to contribute

1. Clone the repository:
   ```
   git clone https://github.com/aegimas-kdu/attack-defense.git
   cd attack-defense
   ```
2. Set your git identity:
   ```
   git config user.name "Your Full Name"
   git config user.email "your.email@example.com"
   ```
3. Work on your part, run `python -m pytest`, then:
   ```
   git pull origin main
   git add <your files>
   git commit -m "Your descriptive message"
   git push origin main
   ```

See [docs/TEAM_WORKFLOW.md](docs/TEAM_WORKFLOW.md) for the team's conventions.
