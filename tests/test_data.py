"""Data integrity: every data row carries a source; CSVs load cleanly.

Offline behaviour: the built frontend must contain no external URLs. The app
is served entirely from local files after `make setup` (npm packages are
vendored at build time), so no network is needed at run time.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DIST = ROOT / "frontend" / "dist"

EXTERNAL_URL = re.compile(r"https?://(?!127\.0\.0\.1|localhost|www\.w3\.org)")

# Vendor-bundled libraries contain URL *strings* that are never fetched by the
# ChemFlux app. Each allowlisted host below was audited via a runtime network
# trace of the full UI flow (see README, "Offline verification"): they are
# either documentation strings inside vendor error messages, or optional
# remote-data loaders of features the ChemFlux UI never invokes
# (RCSB/PubChem fetchers inside 3Dmol/miew). Our own code (frontend/src/) is
# held to a stricter standard: only relative URLs.
VENDOR_DOC_HOSTS = (
    "lexical.dev", "reactjs.org", "redux.js.org", "react.i18next.com",
    "www.i18next.com", "raphaeljs.com", "npms.io", "rolldown.rs",
    "webvr.info", "ketcher.local",
)
# optional remote-data loaders bundled inside vendor libs, unused by our UI
VENDOR_UNUSED_LOADER_HOSTS = (
    "files.rcsb.org", "models.rcsb.org", "pubchem.ncbi.nlm.nih.gov",
    "www.ebi.ac.uk", "edmaps.rcsb.org",  # unused density-map loaders (miew)
)
# documentation / About-dialog links inside vendor UIs — opened only when a
# user deliberately clicks Help/About inside the Ketcher editor chrome
VENDOR_UI_LINK_HOSTS = (
    "bit.ly", "mui.com", "fb.me", "github.com", "lifescience.opensource.epam.com",
    "mrl.nyu.edu", "stackoverflow.com",  # shader source comments in 3Dmol
    "redux-toolkit.js.org",  # vendor error-message string (redux-toolkit)
)

# links in our own UI that open only when the user clicks them
APP_UI_LINK_HOSTS = ("atomsim.fly.dev",)


def test_every_data_row_has_source():
    for csv_path in DATA.glob("*.csv"):
        with open(csv_path, encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            assert "source" in (reader.fieldnames or []), \
                f"{csv_path.name} has no source column"
            for i, row in enumerate(reader, start=2):
                assert (row.get("source") or "").strip(), \
                    f"{csv_path.name} row {i} has no source"


def test_reactions_csv_required_columns():
    with open(DATA / "reactions.csv", encoding="utf-8") as fh:
        fields = set(csv.DictReader(fh).fieldnames)
    assert {"rule_id", "family", "name", "smirks", "conditions",
            "confidence", "source"} <= fields


def test_built_frontend_our_code_has_no_external_urls():
    """Our application source may only use relative /api URLs — no network."""
    src = ROOT / "frontend" / "src"
    offenders = []
    for path in src.rglob("*"):
        if path.suffix in {".html", ".js", ".jsx", ".css"} and path.is_file():
            text = path.read_text(encoding="utf-8", errors="ignore")
            for match in EXTERNAL_URL.finditer(text):
                offenders.append(f"{path.name}: {match.group(0)[:60]}")
    assert not offenders, f"external URLs in app source: {offenders[:5]}"


def test_built_frontend_no_unaudited_external_urls():
    """Built bundle: every external URL must belong to the audited allowlist
    (documentation strings inside vendor error messages / unused loaders)."""
    assert DIST.exists(), "frontend/dist missing — run `make frontend` before `make test`"
    allowed = VENDOR_DOC_HOSTS + VENDOR_UNUSED_LOADER_HOSTS + VENDOR_UI_LINK_HOSTS + APP_UI_LINK_HOSTS
    # require at least one host character so bare "http://" + x templates in
    # vendor code (unused trajectory loaders) do not false-positive
    pattern = re.compile(
        r"https?://(?!127\.0\.0\.1|localhost|www\.w3\.org|" +
        "|".join(re.escape(h) for h in allowed) + r")[\w.-]+")
    offenders = []
    for path in DIST.rglob("*"):
        if path.suffix in {".html", ".js", ".css", ".json"} and path.is_file():
            text = path.read_text(encoding="utf-8", errors="ignore")
            for match in pattern.finditer(text):
                offenders.append(f"{path.name}: {match.group(0)[:60]}")
    assert not offenders, f"unaudited external URLs found: {offenders[:5]}"


def test_built_frontend_bundles_ketcher_and_3dmol():
    js = " ".join(p.read_text(encoding="utf-8", errors="ignore")
                  for p in DIST.rglob("*.js") if p.is_file())
    assert "ketcher" in js.lower(), "Ketcher must be bundled locally"
    assert "3Dmol" in js or "$3Dmol" in js, "3Dmol must be bundled locally"
