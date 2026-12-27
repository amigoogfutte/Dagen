"""Kør med: python -m pytest tests"""

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("tolk", Path(__file__).parents[1] / "custom_components/dagen/tolk.py")
tolk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tolk)


@pytest.mark.parametrize("sagt, timer", [
    ("1,5 time", 1.5), ("1.5 time", 1.5), ("halvanden time", 1.5), ("Halvanden", 1.5), ("en time", 1), ("2 timer", 2),
    ("en halv time", 0.5), ("½ time", 0.5), ("2½ time", 2.5), ("to en halv", 2.5), ("to og en halv time", 2.5),
    ("en time og en halv", 1.5), ("tre kvarter", 0.75), ("et kvarter", 0.25), ("et kvarters tid", 0.25),
    ("en time og et kvarter", 1.25), ("1 time og tre kvarter", 1.75), ("45 minutter", 0.75), ("femogfyrre minutter", 0.75),
    ("1 time og 20 minutter", 1.33), ("1 time 30", 1.5), ("1:30", 1.5), ("1.30", 1.5), ("1.25", 1.25), ("0,75", 0.75),
    ("Jeg har været der i 1,5 time.", 1.5), ("der har jeg været i to timer", 2), ("cirka 3 timer", 3),
    ("hele dagen", 7.75), ("en hel dag", 7.75), ("en hel arbejdsdag", 7.75),
    ("fra 7 til 9", 2), ("fra 7 til halv ti", 2.5), ("fra 7.30 til 9.15", 1.75), ("fra klokken 7 til klokken 11", 4),
    ("fra 11 til 2", 3), ("7 til 15.30", 8.5), ("fra kvart over 8 til kvart i ti", 1.5), ("fra halv otte til tolv", 4.5),
    ("", None), ("det ved jeg ikke", None), ("200 timer", None),
])
def test_tid(sagt, timer):
    assert tolk.tid(sagt) == timer


@pytest.mark.parametrize("sagt, sted", [
    ("Rønningevej 12", "Rønningevej 12"), ("rønningevej 12.", "Rønningevej 12"),
    ("Jeg har været på Rønningevej 12", "Rønningevej 12"), ("Nu har jeg været på Rønningevej 12", "Rønningevej 12"),
    ("Så har jeg lige været henne på Skolevej 3, 2. tv", "Skolevej 3, 2. tv"), ("i Langeskov", "Langeskov"),
    ("hos Marianne", "Marianne"), ("Ibsensvej 4", "Ibsensvej 4"), ("Tilstvej 9", "Tilstvej 9"), ("På værkstedet", "Værkstedet"), ("", ""),
])
def test_sted(sagt, sted):
    assert tolk.sted(sagt) == sted


@pytest.mark.parametrize("sagt, varer", [
    ("En kasse skruer, 4 ragplugs og en rulle pap", ["1 kasse skruer", "4 rawlplugs", "1 rulle pap"]),
    ("en kasse skruer fire rawlplugs og en rulle pap", ["1 kasse skruer", "4 rawlplugs", "1 rulle pap"]),
    ("en kasse skruer 4 rawlplugs en rulle pap", ["1 kasse skruer", "4 rawlplugs", "1 rulle pap"]),
    ("Jeg har brugt en kasse skruer, 4 ragplugs og en rulle pap.", ["1 kasse skruer", "4 rawlplugs", "1 rulle pap"]),
    ("Der har jeg brugt to tuber fugemasse", ["2 tuber fugemasse"]),
    ("to og en halv meter fodliste", ["2,5 meter fodliste"]), ("3 meter fodliste og 12 søm", ["3 meter fodliste", "12 søm"]),
    ("fodliste 3 meter", ["3 meter fodliste"]), ("skruer 1 kasse og pap 2 ruller", ["1 kasse skruer", "2 ruller pap"]),
    ("20 skruer 5 gange 80", ["20 skruer 5x80"]), ("en kasse 5 x 80 skruer", ["1 kasse 5x80 skruer"]),
    ("100 stk 5x80 skruer og 2 reglar 45 gange 95", ["100 5x80 skruer", "2 reglar 45x95"]),
    ("en kasse 90 mm skruer 2 patroner fuge", ["1 kasse 90 mm skruer", "2 patroner fuge"]),
    ("2 stk. gipsplader", ["2 gipsplader"]), ("4 plader", ["4 plader"]), ("4 plader gips", ["4 plader gips"]),
    ("nogle skruer og lidt fugemasse", ["skruer", "fugemasse"]), ("skruer og søm", ["skruer", "søm"]),
    ("halvanden rulle tape", ["1,5 rulle tape"]), ("en halv pose cement", ["0,5 pose cement"]),
    ("2,5 meter liste", ["2,5 meter liste"]), ("en dør", ["1 dør"]), ("et par hængsler", ["1 par hængsler"]),
    ("femogtyve skruer", ["25 skruer"]), ("en spand med maling", ["1 spand maling"]),
    ("jeg har brugt en trailer fuld affald", ["1 trailer fuld affald"]), ("jeg har kørt en trailer affald", ["1 trailer affald"]),
    ("Ingenting", []), ("ikke noget", []), ("Nej.", []), ("jeg har ikke brugt noget", []), ("ingen", []), ("Ingen materialer", []), ("", []),
])
def test_materialer(sagt, varer):
    ud, billeder = tolk.materialer(sagt)
    assert [tolk.vare_tekst(m) for m in ud] == varer
    assert not billeder


def test_billeder_naevnt():
    ud, billeder = tolk.materialer(
        "En kasse skruer, 4 ragplugs og en rulle pap. Og derudover har jeg taget nogle billeder, jeg skal have lagt ind.")
    assert [tolk.vare_tekst(m) for m in ud] == ["1 kasse skruer", "4 rawlplugs", "1 rulle pap"]
    assert billeder
    assert tolk.materialer("ingenting, men jeg har taget billeder") == ([], True)


def test_opremsning():
    assert tolk.opremsning([]) == ""
    assert tolk.opremsning(["a"]) == "a"
    assert tolk.opremsning(["a", "b", "c"]) == "a, b og c"


@pytest.mark.parametrize("sagt, ud", [
    ("skiftet to vinduer i stuen", ("Skiftet to vinduer i stuen", False)),
    ("ikke færdig med døren", ("Ikke færdig med døren", False)),
    ("Skiftet en dør og taget billeder", ("Skiftet en dør og taget billeder", True)),
    ("ingenting", ("", False)), ("", ("", False)),
])
def test_lavet(sagt, ud):
    assert tolk.lavet(sagt) == ud
