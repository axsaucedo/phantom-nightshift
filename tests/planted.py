"""Runs the conductor with a part of what 'status --json' prints put in by us: PLANT=FILE.json python3 tests/planted.py [ARGS...]

No engine of ours can be made to ask or to check at will, and the screen takes only that dictionary. FILE has what to change in it:
{"engine": {...}, "low": true, "pieces": {"ID": {"state": "asking", ...}}}. It is read again at every look.
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from conductor import cli

real = cli.view


def view():
    seen = real()
    with open(os.environ["PLANT"], encoding="utf-8") as f:
        plant = json.load(f)
    seen["engine"].update(plant.pop("engine", {}))
    for id, new in plant.pop("pieces", {}).items():
        for p in seen["pieces"]:
            if p["id"] == id:
                p.update(new)
    return {**seen, **plant}


cli.view = view
sys.exit(cli.main(sys.argv[1:]))
