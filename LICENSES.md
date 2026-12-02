# Licences

Policy: only permissive licences (MIT / BSD / Apache). **No GPL components are
used anywhere in this project.** Every third-party dependency and the data
provenance are listed below.

## Python dependencies (requirements.txt)

| Package | Version | Licence | Notes |
| --- | --- | --- | --- |
| Flask | 3.1.3 | BSD-3-Clause | web framework |
| Werkzeug | 3.1.9 | BSD-3-Clause | Flask dependency |
| RDKit | 2026.09.2 | BSD-3-Clause | chemistry engine (Open-Source Cheminformatics Foundation) |
| pytest | 9.0.2 | MIT | test framework |

## Frontend dependencies (frontend/package.json)

| Package | Version | Licence | Notes |
| --- | --- | --- | --- |
| ketcher-react | 3.21.0 | Apache-2.0 | structure editor UI (EPAM) |
| ketcher-core | 3.21.0 | Apache-2.0 | editor domain model |
| ketcher-standalone | 3.21.0 | Apache-2.0 | local Indigo service (worker bundled, offline) |
| 3dmol | 3.0.0 | BSD-3-Clause | 3D molecular viewer |
| react / react-dom | 18.3.1 | MIT | runtime host required by Ketcher |
| vite | (devDependency) | MIT | bundler |
| vite-plugin-node-polyfills | (devDependency) | MIT | Node builtins for the browser |

Note: Ketcher is a React component, so React is vendored as its runtime host.
The ChemFlux application code itself is plain ES modules (no framework).

## Data provenance (see also data/*.csv `source` columns)

- Thermochemistry: transcribed from Wikipedia's *Standard enthalpy of
  formation* and *Standard Gibbs free energy of formation* tables and the
  per-compound *(data page)*s (NIST/CODATA-derived values).
- Standard electrode potentials: Wikipedia *Standard electrode potential
  (data page)* table (CRC/Bard/Atkins-cited rows).
- Ksp: *Table of Solubility Product Constants (Ksp at 25 °C)*, University of
  Massachusetts (owl.oit.umass.edu).
- pKa: GWU CLAS *Table of Acids with Ka and pKa Values*; UT Austin gchem Ka
  table.
- Molecule library: compound identities cross-referenced to PubChem CIDs.
- Reaction rules: curated SMIRKS authored for this project; each row cites a
  textbook (Clayden, Greeves & Warren, *Organic Chemistry*, 2nd ed.).
- Held-out reaction test set: textbook-derived cases in
  tests/data/reactions_test.csv (dataset cf-textbook-v1).

## This project

- Code licence: MIT (see below). Data files: the tables above are factual data
  transcriptions with sources; keep the source columns when redistributing.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, subject to the following conditions:

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.

## Fonts
IBM Plex Sans, IBM Plex Mono, Newsreader via @fontsource: SIL Open Font License 1.1, bundled locally (offline).
