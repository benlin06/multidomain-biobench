"""
Send bioacoustics cases to a model and save its answers for scoring.

Sets: trackb_v0, pilot_v0 (folders in tasks/bioacoustics/, each with input.jsonl and images/).
The spectrogram images are not in this repo; put them in tasks/bioacoustics/<set>/images/.

  pip install anthropic openai google-genai
  export ANTHROPIC_API_KEY=...      (or OPENAI_API_KEY / GEMINI_API_KEY)
  python3 scripts/run_bioacoustics.py --set trackb_v0 --provider anthropic --model MODEL --limit 10

Answers go to results/bioacoustics/<set>__<model>.jsonl; rerunning skips cases already answered.
Then score:
  python3 grader/grade_bioacoustics_trackb.py --key tasks/bioacoustics/trackb_v0/answer_key.csv --responses results/bioacoustics/<file>.jsonl
  python3 grader/grade_bioacoustics_pilot.py --key tasks/bioacoustics/pilot_v0/answer_key.csv --responses results/bioacoustics/<file>.jsonl
"""
import argparse, base64, json, os, random, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tasks" / "bioacoustics"


def load_systems():
    """system prompts from prompt.md: `## <system_id>` followed by a fenced block"""
    import re
    text = (HERE / "prompt.md").read_text(encoding="utf-8")
    return {m.group(1): m.group(2) for m in re.finditer(r"^## (\S+)\n.*?```\n(.*?)\n```", text, re.S | re.M)}


def b64(p):
    return base64.standard_b64encode(Path(p).read_bytes()).decode()


def build_parts(case, img_dir):
    """text + images in order; each image is preceded by its label so 'Image 2' in the prompt is unambiguous"""
    parts = []
    for i, name in enumerate(case.get("images") or [], 1):
        parts.append(("text", f"Image {i}:"))
        parts.append(("image", img_dir / name))
    parts.append(("text", case["prompt"]))
    return parts


# ------------------------------------------------------------------ providers
def call_anthropic(case, parts, model, max_tokens):
    import anthropic
    client = call_anthropic.client = getattr(call_anthropic, "client", None) or anthropic.Anthropic()
    content = []
    for kind, v in parts:
        if kind == "text":
            content.append({"type": "text", "text": v})
        else:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64(v)}})
    r = client.messages.create(model=model, max_tokens=max_tokens, system=case.get("system") or "",
                               messages=[{"role": "user", "content": content}])
    return "".join(b.text for b in r.content if getattr(b, "type", "") == "text"), \
        dict(input_tokens=r.usage.input_tokens, output_tokens=r.usage.output_tokens)


def call_openai(case, parts, model, max_tokens):
    from openai import OpenAI
    client = call_openai.client = getattr(call_openai, "client", None) or OpenAI()
    content = []
    for kind, v in parts:
        if kind == "text":
            content.append({"type": "text", "text": v})
        else:
            content.append({"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64(v), "detail": "high"}})
    msgs = [{"role": "system", "content": case.get("system") or ""}, {"role": "user", "content": content}]
    r = client.chat.completions.create(model=model, messages=msgs, max_completion_tokens=max_tokens)
    u = r.usage
    return r.choices[0].message.content or "", dict(input_tokens=u.prompt_tokens, output_tokens=u.completion_tokens)


def call_gemini(case, parts, model, max_tokens):
    from google import genai
    from google.genai import types
    client = call_gemini.client = getattr(call_gemini, "client", None) or genai.Client()
    contents = [v if kind == "text" else types.Part.from_bytes(data=Path(v).read_bytes(), mime_type="image/png")
                for kind, v in parts]
    r = client.models.generate_content(model=model, contents=contents, config=types.GenerateContentConfig(
        system_instruction=case.get("system") or None, max_output_tokens=max_tokens))
    um = getattr(r, "usage_metadata", None)
    return r.text or "", dict(input_tokens=getattr(um, "prompt_token_count", None),
                              output_tokens=getattr(um, "candidates_token_count", None))


def call_dummy(case, parts, model, max_tokens):
    """no API: answers at random from the options, to test the plumbing end to end"""
    opts = case.get("options") or ["unknown"]
    return json.dumps({"species": random.choice(opts), "letter": "A", "region": random.choice(opts),
                       "n_species": 2, "n_individuals": 2, "temperature_c": 22, "warmer": "A",
                       "insect_present": True, "group": "Orthoptera", "confidence": 0.5}), {}


PROVIDERS = dict(anthropic=call_anthropic, openai=call_openai, gemini=call_gemini, dummy=call_dummy)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, help="pilot_v0 or trackb_v0 (folder next to this script)")
    ap.add_argument("--provider", required=True, choices=sorted(PROVIDERS))
    ap.add_argument("--model", required=True)
    ap.add_argument("--limit", type=int, default=None, help="only run this many cases (a cheap first test)")
    ap.add_argument("--tasks", default=None, help="comma-separated task/format filter, e.g. B1_hier,B3_warmer")
    ap.add_argument("--workers", type=int, default=4, help="parallel requests")
    ap.add_argument("--max_tokens", type=int, default=1024)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    set_dir = HERE / a.set
    img_dir = set_dir / "images"
    cases = [json.loads(l) for l in open(set_dir / "input.jsonl", encoding="utf-8")]
    systems = load_systems()
    for c in cases:
        c["system"] = systems[c["system_id"]]
    if a.tasks:
        want = set(a.tasks.split(","))
        cases = [c for c in cases if c.get("task", c.get("format")) in want]
    missing = {n for c in cases for n in (c.get("images") or []) if not (img_dir / n).exists()}
    if missing:
        raise SystemExit(f"{len(missing)} images missing in {img_dir} (the spectrogram images are not in this repo)")

    out = Path(a.out or ROOT / "results" / "bioacoustics" / f"{a.set}__{a.model.replace('/', '_')}.jsonl")
    out.parent.mkdir(exist_ok=True)
    done = set()
    if out.exists():
        for l in open(out, encoding="utf-8"):
            r = json.loads(l)
            if r.get("response") is not None: done.add(r["case_id"])
    todo = [c for c in cases if c["case_id"] not in done]
    random.Random(0).shuffle(todo)                       # mixes tasks, so --limit samples every task
    if a.limit: todo = todo[: a.limit]
    print(f"{len(cases)} cases in set, {len(done)} already answered, running {len(todo)} -> {out}")

    call = PROVIDERS[a.provider]; lock = Lock(); tok = [0, 0]; n_ok = n_err = 0

    def one(case):
        parts = build_parts(case, img_dir)
        for attempt in range(6):
            try:
                text, usage = call(case, parts, a.model, a.max_tokens)
                return case, text, usage, None
            except Exception as e:                        # rate limits, overload, network: back off and retry
                err = f"{type(e).__name__}: {e}"
                if any(s in err for s in ("401", "403", "invalid x-api-key", "API key", "not_found", "404")):
                    return case, None, {}, err            # wrong key / model name: don't retry
                time.sleep(min(60, 2 ** attempt + random.random()))
        return case, None, {}, err

    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex, open(out, "a", encoding="utf-8") as fh:
        for i, fut in enumerate(as_completed([ex.submit(one, c) for c in todo]), 1):
            case, text, usage, err = fut.result()
            with lock:
                fh.write(json.dumps(dict(case_id=case["case_id"], model=a.model, response=text, error=err,
                                         **{k: v for k, v in usage.items() if v is not None}), ensure_ascii=False) + "\n")
                fh.flush()
                if err: n_err += 1; print("  error", case["case_id"], err[:160])
                else: n_ok += 1
                tok[0] += usage.get("input_tokens") or 0; tok[1] += usage.get("output_tokens") or 0
                if i % 20 == 0 or i == len(todo):
                    print(f"  {i}/{len(todo)}  ok {n_ok}  errors {n_err}  tokens in {tok[0]:,} out {tok[1]:,}  {time.time()-t0:.0f}s")
    # keep one answered line per case in the results file; failures go to a side file and are retried next run
    rows = [json.loads(l) for l in open(out, encoding="utf-8")]
    good = {r["case_id"]: r for r in rows if r.get("response") is not None}
    bad = [r for r in rows if r.get("response") is None and r["case_id"] not in good]
    with open(out, "w", encoding="utf-8") as fh:
        for r in good.values(): fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    if bad:
        with open(out.with_suffix(".errors.jsonl"), "w", encoding="utf-8") as fh:
            for r in bad: fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"{len(bad)} cases failed (see {out.with_suffix('.errors.jsonl').name}); run the same command again to retry them.")
    print(f"{len(good)} of {len(cases)} cases answered in {out.name}")


if __name__ == "__main__":
    main()
