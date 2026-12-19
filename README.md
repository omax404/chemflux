<img width="1024" height="1024" alt="chemflux_universal_logo" src="https://github.com/user-attachments/assets/df006ec3-2d5e-42d3-b7f4-723d0a628b64" />
# ChemFlux Universal

A modular, offline-first chemistry workbench: draw a structure, inspect
descriptors, view 3D conformers, run rule-based reaction prediction, and
simulate a virtual lab. Built as an engineering-student project. **Every result
shows its value, units, method, data source, and confidence (high/medium/low).
When nothing can answer, it returns "no prediction" instead of inventing a value.**

Status: **core roadmap phases implemented** (Foundation, Reaction engine,
Thermodynamics + equilibrium, 3D + torsion scan, Virtual lab, Kinetics,
Notebook + packaging + learning layer), plus A vs B molecule comparison,
CSV/PDF export, and a native Windows desktop wrapper (`desktop.py` / `pywebview`).
Developed with AI-assisted coding and verified locally with RDKit and pytest.

## Quick start (one command each)

```bash
make setup      # python deps + frontend vendor (npm ci) + Vite build
make run        # http://127.0.0.1:5001 — fully offline after setup
make test       # CI script: the whole pytest suite (150+ tests)
make report     # per-family reaction-engine metrics on the held-out test set
make package    # wheel + sdist into dist/
```

Requirements: Python 3.11+, Node/npm (only for `make setup`/`make frontend`;
`make run` serves the prebuilt `frontend/dist` without Node).

## Architecture (extensible by design)

```
core/      molecule model (SMILES/MOL/InChI), result envelope, structured
           errors, plugin registry, notebook store
plugins/   props · structure3d · predict · search · analyse · thermo ·
           equilibrium · lab · kinetics · notebook — each declares
           name, inputs, outputs, confidence rules, cost
engine/    reaction-rule CSV loader, thermochemistry, equilibrium solvers,
           lab bench, torsion scan, kinetics math, family metrics
data/      CSV/JSON only. Every row has a `source` column. No row without
           a source. Adding a reaction rule = adding ONE CSV row.
frontend/  plain ES modules + Vite; Ketcher + 3Dmol bundled locally
tests/     pytest suite; held-out reaction test data with sources
```

Plugin kinds are served at `GET /api/plugins`; unknown kinds return a
structured 404. Registering a new plugin or reaction rule requires **zero
changes to core/** (proven by tests).

## API

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/api/props` | POST | molecular descriptors (legacy contract + provenance envelope) |
| `/api/3d` | POST | ETKDGv3 + MMFF94 conformer, molblock + energy |
| `/api/3d/scan` | POST | relaxed MMFF94 torsion scan → animation frames |
| `/api/predict` | POST | rule-based reaction prediction (shows which rule fired) |
| `/api/predict/report` | GET | per-family coverage/precision on the held-out test set |
| `/api/search` | POST | substructure search over the local library |
| `/api/analyse` | POST | composite: descriptors + functional groups + rules |
| `/api/thermo` | POST | ΔH/ΔG/K via Hess's law from sourced formation values |
| `/api/equilibrium` | POST | pH, buffers, Ksp, ICE tables, cell potentials |
| `/api/lab` | POST | virtual lab: mix, pH, precipitates, titration curves |
| `/api/lab/species` | GET | available lab species |
| `/api/kinetics` | POST | Arrhenius, integrated laws, order/k fitting |
| `/api/notebook` | POST | save/list/get/delete experiment notebooks |
| `/api/learn/<topic>` | GET | learning-layer explanations with sources |
| `/api/health`, `/api/plugins` | GET | status and plugin metadata |

Every failure returns `{error, code, hint}` (e.g. `INVALID_SMILES`,
`NO_CONFORMER`, `UNKNOWN_SPECIES`), with appropriate HTTP status codes.

## Test data policy

- Expected values come from **named external tables**, transcribed with a
  `source` column: Wikipedia/NIST thermochemistry tables, UMass Ksp table,
  GWU/UT Austin pKa tables, PubChem CIDs for identity cross-references.
- Reaction truth data: TRAIN set documents what rules were authored against;
  the held-out TEST set (`tests/data/reactions_test.csv`, dataset
  `cf-textbook-v1`) contains substrates never used while authoring rules.
- Metrics are **per family** (coverage = fired/n, precision = correct/fired).
  No blended "accuracy" is reported anywhere (enforced by a test).
- Values that could not be verified online are left BLANK in the CSVs and the
  engine answers "no prediction" for them (e.g. ΔGf of CH4(g)).
- Unverified but useful rows are marked `medium` confidence and are never used
  as test anchors.

Current regression check (`make report`): passes on a small curated set of 26
textbook-derived cases across 12 families (`cf-textbook-v1`). Because the set
is small and curated, these numbers are a sanity check on the rule engine,
**not** a general benchmark against large reaction datasets such as USPTO or ORD.

## Offline verification procedure

1. `make test` includes `test_built_frontend_no_unaudited_external_urls`:
   the built bundle may contain only audited vendor URL strings (error
   messages, optional unused loaders, About-dialog links — all listed in
   `tests/test_data.py`).
2. A runtime network trace of the full UI flow (load molecule → Analyse → 3D
   → Predict) with a headless browser showed **all 40 requests hitting
   127.0.0.1** — zero external requests. Ketcher's Indigo worker is bundled
   into the JS (no wasm fetch).
3. To reproduce: `make run`, then trace requests with any browser devtools.

## Known limits (honest)

**Reaction prediction**
- Single-step SMARTS rules only; no regiochemistry/stereochemistry control
  (substituted aromatics fire at every ring C-H and report all isomers).
- Scope: 16 curated families; anything outside returns "no prediction".
- Held-out metrics (26 cases) come from a curated textbook-derived set, not
  from USPTO/ORD dumps — importing those is future work; the per-family
  reporting pipeline is ready for larger datasets.

**Thermodynamics / equilibrium**
- Standard states only, 298.15 K, no Cp/Kirchhoff temperature corrections.
- Formation values transcribed from reference tables: rounding ~0.1-1 kJ/mol.
  Several ΔGf values are intentionally blank → K returns "no prediction".
- Only the species in data/thermo.csv and couples in data/potentials.csv are
  known; anything else is `UNKNOWN_SPECIES`.
- H2SO4 modelled as delivering 2 H+ (second dissociation treated as complete).
- F-, CO3(2-) are inert spectators for pH (their acid pKa values were not
  verified) but still participate in Ksp precipitation.

**Virtual lab**
- Ideal dilute solutions at 298.15 K; activity coefficients neglected.
- Buffers use Henderson-Hasselbalch (medium confidence).
- pH solvers cover strong systems, monoprotic weak acids, buffers, salt
  hydrolysis; multi-weak-acid mixtures return "no prediction".
- Precipitation is a thermodynamic snapshot (no supersaturation kinetics).

**3D**
- Minimised conformers are local minima; MMFF94 covers organic CHONX only
  (UFF fallback marked low confidence).
- Torsion scans assume the selected dihedral is the chemistry of interest.

**Frontend & packaging**
- Ketcher 3.x ships as a React component, so React is vendored as its runtime
  host (MIT, Apache-2.0); the app code itself is plain ES modules.
- Built with AI-assisted development; core chemistry math, rule matching,
  equilibrium solvers, and plugin contracts are tested with pytest and RDKit.

## Running tests

```bash
make test      # 150+ tests: API contracts, RDKit reference properties,
               # 3D determinism, held-out reaction metrics, structured errors,
               # offline bundling, thermo/equilibrium/lab/kinetics math
make report    # prints the per-family coverage/precision table
```

## Public deployment (Render)

The root `render.yaml` defines a free Docker web service. In Render, create a
new Blueprint and connect this repository; Render builds the frontend and
serves it with Flask through Gunicorn. The health check uses `/api/health`.
Free instances may sleep when idle, and their filesystem is ephemeral, so
saved notebooks are not durable across restarts or redeploys.

The notebook API currently has no user authentication or per-user isolation.
On a public deployment, saved notebooks share one store and must not contain
private or sensitive research. Add authentication and persistent per-user
storage before using the public service for confidential or durable notebooks.

## License

Code is released under the [MIT License](LICENSE). Third-party dependency
licenses and data provenance are documented in [LICENSES.md](LICENSES.md).
