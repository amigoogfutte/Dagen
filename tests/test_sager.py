"""De samme prøver for Python-udgaven og for appens udgave (kræver node)."""

import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROD = Path(__file__).parents[1]
_spec = importlib.util.spec_from_file_location("sager", ROD / "custom_components/dagen/sager.py")
sager = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sager)
DATA = json.loads((ROD / "tests/sager.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("sted, sag, antal", DATA["proever"])
def test_find(sted, sag, antal):
    fundet, n = sager.find(sted, DATA["sager"])
    assert (fundet and fundet["id"], n) == (sag, antal)


@pytest.mark.skipif(not shutil.which("node"), reason="node mangler")
def test_appen_goer_det_samme():
    html = (ROD / "custom_components/dagen/www/index.html").read_text(encoding="utf-8")
    kode = re.search(r"// <find-sag>(.*?)// </find-sag>", html, re.S).group(1)
    js = f"{kode}\nconst D={json.dumps(DATA)};console.log(JSON.stringify(D.proever.map(p=>{{const r=findSag(p[0],D.sager);return [p[0],r.sag&&r.sag.id,r.antal]}})))"
    ud = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(ud) == DATA["proever"]


def test_laes(tmp_path):
    assert sager.laes(tmp_path / "x.json") == []
    f = tmp_path / "u.json"
    f.write_text(json.dumps({"s1": {"id": "s1", "kind": "sag", "nr": 12, "bf": "CIV"}, "s2": {"kind": "sag", "deleted": True}, "p": {"kind": "post"}}))
    assert sager.laes(f) == [{"id": "s1", "nr": "12", "adresse": "", "tekst": "", "bf": "CIVICA", "lukket": False}]
