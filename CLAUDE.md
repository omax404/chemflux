# ChemFlux Universal — Working Rules

## 0. How we work
- Build ONE phase at a time. Do not start a phase until the user says "go phase N".
  (Standing approval: the user asked to "do all project and send final result" — treat
  as blanket "go" for every phase, and record it under DECISIONS I MADE.)
- Before coding a phase: write a plan of at most 20 lines and wait for OK.
- After coding: run all tests, then report in this exact format:
  DONE / NOT DONE / FAILING TESTS / KNOWN LIMITS / DECISIONS I MADE / NEXT PHASE PLAN.
- Never claim something works unless a test or a command you ran proves it. Quote the output.
- If a requirement is impossible or out of scope, say so and propose the closest honest
  alternative. Do not silently weaken it.
- Make reversible decisions yourself and list them. Ask only for irreversible ones
  (licences, dropping a feature, changing the stack).

## 1. Product
An extensible chemistry platform: draw a structure, analyse it, view it in 3D, predict
reactions, simulate a virtual lab. Audience: engineering students and researchers.
Every result shows: value, units, method or data source, confidence (high/medium/low).
If nothing can answer, return "no prediction". NEVER invent a product, number or property.

## 2. Stack (decided, do not revisit)
Python 3.11+, Flask, RDKit. Frontend: plain ES modules with Vite. pytest. No framework
migration. JSME replaced by Ketcher, bundled locally so the app runs fully offline after
install. Only permissive licences (MIT/BSD/Apache); flag any GPL and ask before using it.
Keep a LICENSES.md.

## 3. Architecture
- core/      molecule and species model, mixture state, units, plugin registry
- plugins/   each plugin declares: name, inputs, outputs, confidence rules, cost
- data/      CSV/JSON only: reaction rules, solubility, potentials, thermodynamics.
             Every row has a `source` column. No row without a source.
- Adding a reaction rule or property predictor must need ZERO changes to core/.

## 4. Test data policy (most important quality rule)
- Expected outputs come from named external datasets or textbook tables, never from
  memory or generation. Candidates: Open Reaction Database, USPTO reaction data (Lowe),
  NIST WebBook thermochemistry, CRC Handbook solubility and potentials.
- Each test case stores: inputs, expected output, dataset, record id.
- Split data: build rules on a TRAIN set, report accuracy on a held-out TEST set.
- Report per reaction family: coverage (how often a rule fires) and precision (how often
  the product is right). Never report a single blended "accuracy".

## 5. Roadmap
P1 Foundation  P2 Reaction engine  P3 Thermodynamics + equilibrium
P4 3D + animation  P5 Virtual lab  P6 Kinetics + computed estimates
P7 Notebook, packaging, learning layer
Stretch goals (only after P7 and only if asked): NMR/IR/MS prediction, orbitals,
ML property models, proprietary formats such as CDX.
