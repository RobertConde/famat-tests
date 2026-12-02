"""Split each Test's transcript into questions with an LLM, then check the split.

Usage: uv run split.py [--model qwen3.6-27b-6bit] [--source olmocr-2-7b-6bit] [--tid N] [--force] [--reparse]
Writes runs/split-<family>/<tid>.raw.txt (the model's output), <tid>.json (parsed; skipped if present)
and checks.json. The transcript goes in as text, page by page with page markers; the model returns one JSON object.
--reparse re-parses the saved raw outputs without loading the model.
"""

import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path

import mlx.core as mx

from compare import CHOICE, PAGES, RUNS, load, split_questions
from run import MODELS

SPLIT_PROMPT = """Below is the transcript of a high-school math competition test, page by page. It was made by OCR, \
in Markdown with LaTeX math. Split it into its questions.

Return only one JSON object, no prose and no code fence, in this shape:
{{"questions": [{{"number": 1, "stem": "...", "choices": {{"A": "...", "B": "..."}}, \
"figure_placeholders": ["..."], "depends_on_instructions": null}}], "answer_key": null}}

Rules:
- One object per question, in order, numbered as printed. Do not skip, merge, renumber or invent questions.
- "stem": the question text exactly as transcribed (keep the LaTeX), without its number and without its answer choices.
- "choices": every answer choice under its letter, uppercased ("a." becomes "A"), text exactly as transcribed. \
Use {{}} when the question has no choices.
- "figure_placeholders": every figure placeholder or image tag in the question, copied exactly (e.g. "![...](...)"). \
Use [] when there are none.
- "depends_on_instructions": if the question depends on instructions printed elsewhere on the test (e.g. \
"E. NOTA means none of the above", "Use the table for questions 5-7", "Assume all angles are in degrees"), \
copy those instructions here; otherwise null.
- Ignore page headers, footers, the test title and general directions except where a question depends on them.
- "answer_key": if the test includes an answer key, a JSON object mapping each question number (as a string) to \
its answer exactly as printed, e.g. {{"1": "B"}}. Otherwise null. Do not include worked solutions anywhere.
- Never solve a question or correct its text.

TRANSCRIPT

{transcript}"""


def collapse_repeats(text: str, keep: int = 3) -> str:
    """OCR loops (e.g. olmOCR printing 1,800 rows of dots on 8073 p-5) become one marker line."""
    out, run = [], 0
    lines = text.splitlines()
    for i, line in enumerate(lines):
        run = run + 1 if i and line == lines[i - 1] and line.strip() else 1
        if run <= keep:
            out.append(line)
        if run > keep and (i + 1 == len(lines) or lines[i + 1] != line):
            out.append(f"[previous line repeated {run - keep} more times]")
    return "\n".join(out)


def transcript(source: str, test: dict) -> str:
    pages = [(RUNS / source / str(test["tid"]) / f"{Path(p).stem}.md").read_text() for p in test["pages"]]
    return "\n\n".join(f"=== Page {i} ===\n{collapse_repeats(text.strip())}" for i, text in enumerate(pages, 1))


def parse_json(text: str, latex_commands: set[str]) -> dict:
    """Parse the model's JSON, escaping the LaTeX backslashes it often leaves bare (\\( or \\frac in a string).
    A backslash before a command name that appears in the source transcript is LaTeX; otherwise a valid JSON
    escape (\\n, \\", \\uXXXX ...) is kept and anything else is escaped."""
    text = re.sub(r"\A.*?</think>", "", text, flags=re.S)  # in case the template still emits reasoning
    text = text[text.find("{"):text.rfind("}") + 1]

    def fix(m: re.Match) -> str:
        if m[0] == "\\\\":
            return m[0]
        if m[1]:  # backslash + letters
            if m[1] in latex_commands:
                return "\\\\" + m[1]
            if m[1][0] in "bfnrt" or re.fullmatch(r"u[0-9a-fA-F]{4}.*", m[1]):
                return m[0]
            return "\\\\" + m[1]
        return m[0] if m[2] in '"/' else "\\\\" + m[2]

    return json.loads(re.sub(r"\\\\|\\([a-zA-Z]+)|\\(.)", fix, text, flags=re.S))


def check(result: dict, source_questions: dict[int, str], expected_n: int) -> dict:
    """Numbering 1..N, N = compare.py's count, key length = N, and choice letters per question vs the source."""
    all_numbers = [q.get("number") for q in result.get("questions", [])]
    numbers = [x for x in all_numbers if isinstance(x, int)]
    extras = [x for x in all_numbers if not isinstance(x, int)]  # e.g. tiebreakers "T1".."T3" on 2453
    n = len(numbers)
    numbering_ok = numbers == list(range(1, n + 1))
    key = result.get("answer_key")
    letter_mismatches = []
    by_number = {q.get("number"): q for q in result.get("questions", [])}
    for num, text in source_questions.items():
        letters = sorted({m.upper() for m in CHOICE.findall(text)})
        got = sorted((by_number.get(num, {}).get("choices") or {}).keys())
        if letters != got:
            letter_mismatches.append(dict(number=num, source=letters, split=got))
    return dict(
        n=n, expected_n=expected_n, extras=extras, numbering_ok=numbering_ok, n_matches=n == expected_n,
        missing=sorted(set(range(1, max(numbers + [expected_n]) + 1)) - set(numbers)),
        repeated=sorted(k for k, c in Counter(numbers).items() if c > 1),
        has_key=key is not None, key_len=len(key) if key else None,
        key_ok=None if key is None else len(key) == n,
        letter_mismatches=letter_mismatches,
    )


def expected_counts(manifest: list[dict]) -> dict[int, int]:
    """The most common question count across the laptop's 7 transcribers (compare.py's reference before Qwen3.6)."""
    models = [m for m in MODELS if not m.startswith("qwen3.6") and (RUNS / m).is_dir()]
    data = {m: load(m, manifest) for m in models}
    models = [m for m in models if len(data[m]) == len(manifest)]
    return {t["tid"]: Counter(len(data[m][t["tid"]]) for m in models).most_common(1)[0][0] for t in manifest}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3.6-27b-6bit", choices=MODELS)
    ap.add_argument("--source", default="olmocr-2-7b-6bit", help="transcriber whose transcript is split")
    ap.add_argument("--tid", type=int, help="only this Test")
    ap.add_argument("--force", action="store_true", help="redo Tests that already have output")
    ap.add_argument("--reparse", action="store_true", help="only re-parse saved raw outputs; no model")
    ap.add_argument("--max-tokens", type=int, default=24000)
    args = ap.parse_args()

    manifest = json.loads((PAGES / "manifest.json").read_text())
    tests = [t for t in manifest if args.tid in (None, t["tid"])]
    out_dir = RUNS / f"split-{args.model.split('-')[0]}"  # e.g. runs/split-qwen3.6
    out_dir.mkdir(parents=True, exist_ok=True)
    todo = [] if args.reparse else [t for t in tests if args.force or not (out_dir / f"{t['tid']}.json").exists()]

    if todo:
        from mlx_vlm import apply_chat_template, generate, load as load_model

        t0 = time.time()
        model, processor = load_model(MODELS[args.model][0])
        print(f"{args.model}: loaded in {time.time() - t0:.0f}s, {len(todo)} Tests to split", flush=True)
        for t in todo:
            prompt = SPLIT_PROMPT.format(transcript=transcript(args.source, t))
            formatted = apply_chat_template(processor, model.config, prompt, num_images=0)
            mx.reset_peak_memory()
            start = time.time()
            res = generate(model, processor, formatted, max_tokens=args.max_tokens, temperature=0.0, verbose=False)
            meta = dict(model=args.model, source=args.source, seconds=round(time.time() - start, 1),
                        prompt_tokens=getattr(res, "prompt_tokens", None),
                        generation_tokens=getattr(res, "generation_tokens", None),
                        peak_gb=round(mx.get_peak_memory() / 1e9, 2))
            (out_dir / f"{t['tid']}.raw.txt").write_text(res.text)
            (out_dir / f"{t['tid']}.meta.json").write_text(json.dumps(meta) + "\n")
            print(f"  {t['tid']}: {meta['seconds']}s, {meta['generation_tokens']} tokens, peak {meta['peak_gb']} GB",
                  flush=True)

    # Parse every saved raw output that was just generated or that --reparse asks for.
    for t in tests:
        raw, meta_path = out_dir / f"{t['tid']}.raw.txt", out_dir / f"{t['tid']}.meta.json"
        if not raw.exists() or not meta_path.exists() or not (args.reparse or t in todo):
            continue
        commands = set(re.findall(r"\\([a-zA-Z]+)", transcript(args.source, t)))
        try:
            result = parse_json(raw.read_text(), commands)
        except json.JSONDecodeError as e:
            print(f"  {t['tid']}: invalid JSON ({e}); raw output kept in {raw.name}", flush=True)
            (out_dir / f"{t['tid']}.json").unlink(missing_ok=True)
            continue
        result["_meta"] = json.loads(meta_path.read_text())
        (out_dir / f"{t['tid']}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")

    # Checks over every Test that has output.
    expected = expected_counts(manifest)
    checks = {}
    for t in manifest:
        path = out_dir / f"{t['tid']}.json"
        if not path.exists():
            continue
        # Not strip_furniture: it drops numeric choice lines at page edges ("A) 5 B) -1 ... E) NOTA" all reduce
        # to the same letters, so they look like a repeated footer).
        source_q = split_questions(transcript(args.source, t))
        result = json.loads(path.read_text())
        checks[t["tid"]] = check(result, source_q, expected[t["tid"]]) | {"meta": result["_meta"]}
        c = checks[t["tid"]]
        print(f"{t['tid']}: N={c['n']} (expected {c['expected_n']}) numbering_ok={c['numbering_ok']} "
              f"key={c['key_len']} letter_mismatches={len(c['letter_mismatches'])}")
    (out_dir / "checks.json").write_text(json.dumps(checks, indent=2) + "\n")


if __name__ == "__main__":
    main()
