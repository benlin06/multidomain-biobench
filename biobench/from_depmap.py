#!/usr/bin/env python3
"""Turn depmap/items.json (from run_depmap.py build) into a BioBench section."""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "depmap"))
from run_depmap import prompt

data = json.loads((ROOT / "depmap" / "items.json").read_text())
out = []
for it in data["items"]:
    question = prompt(it).split("\n\n")[0]
    choices = {k: f"{it[k]['name']} ({it[k]['lineage']}; {it[k]['disease']})" for k in "AB"}
    out.append({"id": "depmap-" + it["id"], "question": question, "choices": choices,
                "answer": it["answer"], "source": "DepMap: " + ", ".join(data["sources"])})
folder = ROOT / "biobench" / "sections" / "depmap"
folder.mkdir(parents=True, exist_ok=True)
(folder / "items.json").write_text(json.dumps(out, indent=1))
print(f"Wrote {len(out)} DepMap questions")
