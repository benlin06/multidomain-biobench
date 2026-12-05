"""
Per-task grader (copied into every task's tests/ folder). Reads the agent's answer from answer.json in the
working directory, compares it with tests/expected.json and writes one number in [0, 1] to
/logs/verifier/reward.txt, plus the details to /logs/verifier/details.json. Standard library only.

Reward per task type
  B1_hier                 stepped: consecutive correct levels (order > family > genus > species) / levels scorable
  B1_numeric, B1_openset  1 if species correct
  B2_count_*              1 if exact count
  B3_temperature          max(0, 1 - |error| / 10 C)    (1 at 0 C error, 0 at >= 10 C)
  B3_warmer               1 if correct recording
  B5_region_*             1 if correct realm
  B6_abstain              1 if insect present/absent correct (group is reported in details only)
  pilot A, C              1 if species correct;  B: 1 if letter (or species) correct
  pilot D                 mean of: peak within 2 kHz, duration within 1.5x, start within 100 ms
"""
import json, re, sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent
OUT = Path("/logs/verifier")
LEVELS = ["order", "family", "genus", "species"]


def extract_json(text):
    """last parseable {...} object in the reply, after removing <think> blocks and code fences"""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    text = text.replace("```json", "```")
    starts = [m.start() for m in re.finditer(r"\{", text)]
    for s in reversed(starts):
        depth = 0
        for i in range(s, len(text)):
            if text[i] == "{": depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(text[s:i + 1])
                        if isinstance(obj, dict):
                            return obj
                    except json.JSONDecodeError:
                        pass
                    break
    return {}


def norm(s):
    s = re.sub(r"\bsp\.?$", "", str(s).strip().lower())
    return re.sub(r"[^a-z]", "", s)


def num(v):
    try:
        return float(re.findall(r"-?\d+(?:\.\d+)?", str(v))[0])
    except (IndexError, ValueError):
        return None


def truthy(v):
    return str(v).strip().lower() in ("true", "yes", "1", "present")


def grade(task, e, p):
    d = {}
    if task == "B1_hier":
        k = n = 0; stop = False
        for lv in LEVELS:
            t = e.get(lv) or ""
            if not t: continue
            n += 1
            ok = norm(p.get(lv, "")) == norm(t) or (lv == "family" and e.get("family_alt") and norm(p.get(lv, "")) == norm(e["family_alt"]))
            d[f"{lv}_correct"] = bool(ok)
            if ok and not stop: k += 1
            else: stop = True
        return k / n, d
    if task in ("B1_numeric", "B1_openset", "A_closedset_names", "C_gallery_reference"):
        truth = e.get("answer") or e.get("species")        # pilot key: answer; Track B key: species ("none" for open-set)
        ok = norm(p.get("species", "")) == norm(truth)
        if task == "C_gallery_reference":
            d["top2"] = ok or norm(p.get("runner_up", "")) == norm(truth)
        return float(ok), d
    if task == "B_4way_reference":
        ok = str(p.get("letter", "")).strip().upper()[:1] == e["answer_letter"] or norm(p.get("species", "")) == norm(e["answer"])
        d["picked_hard_distractor"] = norm(p.get("species", "")) == norm(e.get("hard_distractor", ""))
        return float(ok), d
    if task in ("B2_count_species", "B2_count_individuals"):
        v = num(p.get("n_species" if task == "B2_count_species" else "n_individuals"))
        d["predicted"] = v; d["abs_error"] = None if v is None else abs(v - e["n"])
        return float(v is not None and round(v) == e["n"]), d
    if task == "B3_temperature":
        v = num(p.get("temperature_c"))
        if v is None: return 0.0, {"predicted": None}
        err = abs(v - e["temperature_c"])
        d.update(predicted=v, abs_error=err, baseline_abs_error=abs(e["baseline_species_mean"] - e["temperature_c"]))
        return max(0.0, 1 - err / 10), d
    if task == "B3_warmer":
        return float(str(p.get("warmer", "")).strip().upper()[:1] == e["warmer"]), d
    if task.startswith("B5_region"):
        return float(norm(p.get("region", "")).startswith(norm(e["region"].split("(")[0]))), d
    if task == "B6_abstain":
        if "insect_present" not in p: return 0.0, {"error": "insect_present missing"}
        pred = truthy(p["insect_present"])
        d["group_correct"] = bool(e["insect_present"]) and norm(p.get("group", "")) == norm(e["group"])
        return float(pred == bool(e["insect_present"])), d
    if task == "D_measure":
        pk, du, st = num(p.get("peak_khz")), num(p.get("duration_s")), num(p.get("start_s"))
        checks = [pk is not None and abs(pk - e["peak_khz"]) <= 2,
                  du is not None and e["dur_s"] > 0 and 2 / 3 <= du / e["dur_s"] <= 1.5,
                  st is not None and abs(st - e["start_s"]) <= 0.1]
        d.update(peak_ok=checks[0], duration_ok=checks[1], start_ok=checks[2])
        return sum(checks) / 3, d
    raise ValueError("unknown task type " + task)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    e = json.loads((TESTS / "expected.json").read_text())
    ans = None
    for p in (Path.cwd() / "answer.json", Path("/app/answer.json")):
        if p.exists():
            ans = p.read_text(encoding="utf-8", errors="replace"); break
    parsed = extract_json(ans) if ans else {}
    if ans is None:
        reward, details = 0.0, {"error": "no answer.json"}
    elif not parsed:
        reward, details = 0.0, {"error": "no JSON object in the answer"}
    else:
        reward, details = grade(e["task"], e, parsed)
    reward = round(float(min(1.0, max(0.0, reward))), 4)
    (OUT / "reward.txt").write_text(f"{reward}\n")
    (OUT / "details.json").write_text(json.dumps(dict(case_id=e["case_id"], task=e["task"], reward=reward,
                                                      parsed_answer=parsed, valid_json=bool(parsed), **details), default=str))
    print(f"{e['case_id']} {e['task']} reward={reward}")


if __name__ == "__main__":
    main()
