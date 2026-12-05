# Running the spectrogram benchmark on Valkyrie (Vals AI) with a Modal-hosted model

Everything here runs from the **Spectrogram Benchmark** folder in Command Prompt.

## How the pieces fit

- **Datasets.** Each test case becomes one Harbor-format task:
  - `task.toml`: python:3.12-slim image, working dir `/app`
  - `instruction.md`: the prompt
  - `workdir/images/image_1.png …`: the images, numbered in prompt order
  - `tests/`: the grader and the answer, which are only uploaded at grading time
  - The grader writes a score from 0 to 1 to `/logs/verifier/reward.txt`.
- **Agent.** `spectro-agent` makes one call to your Modal model's OpenAI-compatible `/v1/chat/completions` endpoint:
  - It sends the prompt and every image, each labelled "Image k:".
  - It saves the reply to `/app/answer.json` for the grader.
  - It keeps a copy in `/logs/spectro-agent/response.txt`.
  - It only uses the Python standard library, so it installs in seconds.
- **Valkyrie's score** is the mean reward over all tasks in a dataset. For the real tables (per task, per split, per taxonomic level, against baselines), download the answers and run the usual scorers (step 8).

### Reward per task

| Task | Reward |
|---|---|
| B1_hier | Stepped: consecutive correct levels ÷ levels that can be scored |
| B3_temperature | max(0, 1 − \|error\|/10 °C) |
| Pilot D | Mean of three checks: peak within 2 kHz, duration within 1.5×, start within 100 ms |
| Everything else | 1 or 0 |

A reply with no parseable JSON scores 0.

## 1. Pick a model that accepts images

Almost every task is a picture. On Modal's Model API pricing page, **GLM 5.3 and Qwen3.8-Max are text-only**. Use one with image input, for example Qwen3.8-Max VL, GLM 5.4 or Kimi K3.

Create the shared Model API in your Modal environment and wait for it to show **live**. From its request example, copy:

- the exact **model name**, e.g. `moonshotai/Kimi-K3`
- the **service URL**. Your base URL is that URL + `/v1`.

## 2. Build the datasets (once)

> **If `valk dataset push` warns "not stored because they are not part of a task: workdir"**, your CLI drops the
> `workdir/` folder, so the tasks would have no images. Rebuild with the images inside `instruction.md` and push
> again with a new tag:
> ```
> python valkyrie\make_valkyrie.py --embed-images
> valk agent push valkyrie\agent\spectro-agent
> valk dataset push insect-acoustics/trackb-v0 valkyrie\datasets\trackb-v0 --tag v1
> valk dataset push insect-acoustics/pilot-v0  valkyrie\datasets\pilot-v0  --tag v1
> ```
> Then use `--dataset insect-acoustics/trackb-v0@v1` (or `pilot-v0@v1`) in every run command. The agent reads
> the embedded images, and it stops with `MissingImages` instead of answering blind if a task has none.


```
python unpack_images.py                 (skip if trackb_v0\images already has 413 PNGs)
pip install pillow                      (optional: makes the datasets ~3x smaller)
python valkyrie\make_valkyrie.py
```

This creates:

- `valkyrie\datasets\trackb-v0\` with 439 tasks
- `valkyrie\datasets\pilot-v0\` with 200 tasks
- a `*_task_index.csv` for each

## 3. Store the Modal key as a Valkyrie secret (once)

```
valk secret set modal-model-key
```

At the hidden prompt, paste **TOKEN_ID.TOKEN_SECRET**: the `wk-…` id and the `ws-…` secret joined by a period.

## 4. Publish the agent and the datasets

```
valk agent push valkyrie\agent\spectro-agent
valk dataset push insect-acoustics/trackb-v0 valkyrie\datasets\trackb-v0 --tag v0
valk dataset push insect-acoustics/pilot-v0  valkyrie\datasets\pilot-v0  --tag v0
```

If a push complains about the folder format, run `valk dataset check --help` and then check the folder with it. It reports every way a folder departs from the Harbor standard, without uploading anything. Then tell me what it said.

## 5. Run ONE task first

Replace MODEL_NAME and BASE_URL with what you copied in step 1:

```
valk run start --agent spectro-agent --dataset insect-acoustics/trackb-v0 --provider modal --model MODEL_NAME -k base_url BASE_URL --task-range 0:1 --concurrency 1 -s OPENAI_API_KEY modal-model-key --follow
```

- If `valk agent push` printed a different agent name or a version, use that name.
- If `-k base_url BASE_URL` is rejected, try `-k base_url=BASE_URL`.

Copy the run ID, then:

```
valk run show RUN_ID                                 -> should say 1/1 finished, with a score
valk run download RUN_ID --output run-RUN_ID
```

Open the task's `spectro-agent\response.txt` in `run-RUN_ID` and compare it with that task's `tests\expected.json` under `valkyrie\datasets\trackb-v0\<task folder>\`. The reply should be JSON in the requested format, and the score should match what the expected answer implies.

If the task failed, run `valk run errors RUN_ID` and `valk run logs RUN_ID`:

| Error | What it means |
|---|---|
| `ModelAPIError: HTTP 401/403` | Wrong token, or the Modal environment isn't enabled on the proxy token |
| `HTTP 404` | Wrong base URL or model name |
| `ConfigError` | You forgot `-s OPENAI_API_KEY modal-model-key` |

## 6. Full runs

Drop `--task-range` and raise concurrency:

```
valk run start --agent spectro-agent --dataset insect-acoustics/trackb-v0 --provider modal --model MODEL_NAME -k base_url BASE_URL --concurrency 8 -s OPENAI_API_KEY modal-model-key --follow
valk run start --agent spectro-agent --dataset insect-acoustics/pilot-v0  --provider modal --model MODEL_NAME -k base_url BASE_URL --concurrency 8 -s OPENAI_API_KEY modal-model-key --follow
```

- **Rate limits.** If Modal rate-limits, lower `--concurrency`. The agent itself retries 6 times with backoff.
- **Failed tasks.** Rerun failed or stopped tasks with `valk run retry RUN_ID`.

## 7. Valkyrie's summary score

```
valk run results RUN_ID          -> results-RUN_ID.json: final score + each task's grade
```

## 8. Full scoring (the numbers to report)

```
valk run download RUN_ID --output run-RUN_ID
python valkyrie\collect_valkyrie.py run-RUN_ID --set trackb-v0 --model-label MODEL_LABEL
python score_trackb.py --key trackb_v0\answer_key.csv --responses results\trackb-v0__MODEL_LABEL.jsonl
```

For the pilot:

```
python valkyrie\collect_valkyrie.py run-PILOT_RUN_ID --set pilot-v0 --model-label MODEL_LABEL
python pilot_v0\score.py --key pilot_v0\answer_key.csv --responses results\pilot-v0__MODEL_LABEL.jsonl
```

To compare models, run steps 5–8 once per Modal model, each with a different `--model-label`. Then concatenate their `results\*.jsonl` files and score once; the tables group by model.

## What was tested, and what wasn't

**Tested here:**

- Every `task.toml` uses field names from Harbor's task schema (1.4).
- The grader was run on all 639 tasks:
  - perfect answers score 1.0 on every task type
  - random answers score near chance
  - replies without JSON score 0
  - replies wrapped in `<think>` blocks or code fences are handled
- The agent was run against a mock OpenAI-compatible server and checked for:
  - the request shape, with images in order and labels
  - the stripped output section
  - `answer.json` and the logs
  - the error report when the key is missing
- The collector was checked against a fake downloaded run, in both artifact and zip layouts.

**Not tested:**

- A live Valkyrie push or run.
- A live Modal call.

The first one-task run in step 5 is the check for both. The two things most likely to need a small change are the `-k` flag syntax and whether `dataset push` wants a `dataset.toml`. Both would show up in step 4 or 5.
