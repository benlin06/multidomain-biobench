"""
spectro-agent: one-shot vision-language call for the insect spectrogram benchmark.

Reads the task instruction, attaches every image in ./images (image_1.png, image_2.png, ... in order, each
preceded by an "Image k:" label), sends one request to an OpenAI-compatible /chat/completions endpoint
(e.g. a Modal Model API), and writes the reply to ./answer.json for the grader. Standard library only.
"""
import argparse, base64, json, os, random, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

LOG = Path("/logs/spectro-agent")
OUTPUT_MARKER = "## Output instructions"
EMBED_RE = re.compile(r"<<<IMAGE (\S+)\n(.*?)\n>>>", re.S)


def fail(msg):
    err = os.environ.get("VALKYRIE_ERROR_PATH")
    if err:
        Path(err).write_text(msg[:2000] + "\n")
    print(msg, file=sys.stderr)
    sys.exit(1)


def find_images(workdir):
    for d in (workdir / "images", Path("/app/images")):
        if d.is_dir():
            files = sorted(d.glob("image_*.png"), key=lambda p: int(re.findall(r"\d+", p.stem)[-1]))
            if files:
                return files
    return []


def post(url, body, key, timeout=600):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("problem_statement_path")
    ap.add_argument("--task-id", default="")
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--reasoning-effort", default="default", help="e.g. none/low/medium/high; 'default' sends nothing")
    a = ap.parse_args()
    LOG.mkdir(parents=True, exist_ok=True)
    workdir = Path.cwd()

    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        fail("ConfigError: OPENAI_API_KEY is not set (start the run with -s OPENAI_API_KEY modal-model-key)")
    instruction = Path(a.problem_statement_path).read_text(encoding="utf-8")
    prompt = instruction.split(OUTPUT_MARKER)[0].strip()       # file-writing instructions are for tool-using agents
    # images: files in ./images (workdir/ datasets) or base64 blocks at the end of the instruction (--embed-images)
    images_b64 = [base64.b64encode(p.read_bytes()).decode() for p in find_images(workdir)]
    if not images_b64:
        blocks = sorted(EMBED_RE.findall(instruction), key=lambda m: int(re.findall(r"\d+", m[0])[-1]))
        images_b64 = [b.strip() for _, b in blocks]
    images = images_b64
    if "Image 1" in prompt and not images:
        fail("MissingImages: the task refers to images but none were found in ./images or in the instruction")

    content = []
    for i, b in enumerate(images, 1):
        content.append({"type": "text", "text": f"Image {i}:"})
        content.append({"type": "image_url", "image_url": {"url": "data:image/png;base64," + b}})
    content.append({"type": "text", "text": prompt})
    body = {"model": a.model, "max_tokens": a.max_tokens, "messages": [{"role": "user", "content": content}]}
    if a.reasoning_effort and a.reasoning_effort.strip().lower() not in ("default", "", "{reasoning_effort}"):
        body["reasoning_effort"] = a.reasoning_effort.strip().lower()

    base = a.base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        url = base
    else:
        if urllib.parse.urlparse(base).path in ("", "/"):       # bare host (Modal, OpenAI, Anthropic): add /v1
            base += "/v1"
        url = base + "/chat/completions"                       # e.g. Gemini's .../v1beta/openai is kept as is

    t0 = time.time()

    def call(body):
        last = ""; busy_since = time.time()
        attempt = 0
        while attempt < 6:
            try:
                return post(url, body, key)
            except urllib.error.HTTPError as e:
                last = f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}"
                if e.code == 429 and time.time() - busy_since < 600:
                    # endpoint is at its concurrency limit: wait our turn instead of failing the task
                    time.sleep(15 + random.random() * 30)
                    continue
                if e.code == 400 and "max_completion_tokens" in last and "max_tokens" in body:
                    body["max_completion_tokens"] = body.pop("max_tokens")   # newer OpenAI models reject max_tokens
                    continue
                if e.code in (400, 401, 403, 404, 422):
                    fail(f"ModelAPIError: {last}")           # bad key, model name or request: retrying won't help
            except Exception as e:
                last = f"{type(e).__name__}: {e}"
            time.sleep(min(60, 5 * 2 ** attempt))
            attempt += 1
        fail(f"ModelAPIError: no reply after 6 attempts; last error {last}")

    def content_of(msg):
        t = msg.get("content") or ""
        if isinstance(t, list):                                # some servers return content parts
            t = "".join(p.get("text", "") for p in t if isinstance(p, dict))
        return t

    tries = []
    resp = call(body)
    choice = (resp.get("choices") or [{}])[0]
    msg = choice.get("message", {}) or {}
    text = content_of(msg)
    tries.append(dict(finish_reason=choice.get("finish_reason"), usage=resp.get("usage")))
    # reasoning models can spend the whole budget thinking and never write the answer: retry once with double
    tok_key = "max_tokens" if "max_tokens" in body else "max_completion_tokens"
    if not text.strip() and choice.get("finish_reason") == "length" and body[tok_key] < 16384:
        body[tok_key] = min(16384, body[tok_key] * 2)
        resp = call(body)
        choice = (resp.get("choices") or [{}])[0]
        msg = choice.get("message", {}) or {}
        text = content_of(msg)
        tries.append(dict(finish_reason=choice.get("finish_reason"), usage=resp.get("usage"), max_tokens=body[tok_key]))
    reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
    if isinstance(reasoning, list):
        reasoning = "".join(p.get("text", "") for p in reasoning if isinstance(p, dict))
    used_reasoning = False
    if not text.strip() and isinstance(reasoning, str):
        # some servers put the whole reply (answer included) in the reasoning field; use its last JSON object
        for o in reversed(re.findall(r"\{[^{}]*\}", reasoning)):
            try:
                if json.loads(o) and "..." not in o:          # skip restated format examples
                    text, used_reasoning = o, True
                    break
            except ValueError:
                pass
    (LOG / "reasoning.txt").write_text(reasoning if isinstance(reasoning, str) else json.dumps(reasoning), encoding="utf-8")
    (LOG / "response.txt").write_text(text, encoding="utf-8")
    (LOG / "summary.json").write_text(json.dumps({
        "task_id": a.task_id, "model": a.model, "reasoning_effort": body.get("reasoning_effort", "default"), "n_images": len(images), "seconds": round(time.time() - t0, 1),
        "usage": resp.get("usage"), "finish_reason": choice.get("finish_reason"), "tries": tries,
        "reasoning_chars": len(reasoning) if isinstance(reasoning, str) else None,
        "answer_taken_from_reasoning": used_reasoning}, indent=2))
    (workdir / "answer.json").write_text(text, encoding="utf-8")   # the grader extracts the JSON object itself
    if not text.strip():
        fail(f"EmptyResponse: the model returned no text (finish_reason={choice.get('finish_reason')}, usage={resp.get('usage')})")
    print(f"answered {a.task_id} with {len(images)} images in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
