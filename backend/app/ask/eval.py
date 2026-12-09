"""Score a model's interpretations against the evaluation set (ask, "Interpretation quality is measured").

python -m app.ask.eval --model qwen3:8b [--model llama3.1:8b] [--url http://localhost:11434] [--split held-out]

Runs every request through the real client and name resolution (the vocabulary comes from src/data, so no
database is needed) and prints, per field, precision and recall over all requests; the exact-match rate (every
field but not-understood right); and median and p95 latency. Not-understood is scored by recall only: the model
may list harmless extra words. Not part of pytest: it needs a running model.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.ask.ollama import AskUnavailable, OllamaInterpreter
from app.ask.resolve import Resolved, resolve
from app.domain.normalize import normalize
from app.domain.vocabulary import name_table
from app.ingest.pipeline import load_vocabulary
from app.settings import get_settings

EVAL_SET = Path(__file__).with_name("eval_set.json")
FIELDS = ("shelf", "include", "avoid", "prefer", "limit", "nutrients", "diet", "fewerAdditives")


def load_eval_set(path: Path = EVAL_SET) -> list[dict[str, Any]]:
    return json.loads(path.read_text())["requests"]


def items(field_name: str, value: Any) -> set[Any]:
    """A field as a set of facts, so every field is scored the same way."""
    if field_name in ("include", "avoid", "prefer", "limit"):
        return set(value or ())
    if field_name == "nutrients":
        return {(k, float(v)) for k, v in (value or {}).items()}
    if field_name == "fewerAdditives":
        return {True} if value else set()
    return set() if value is None else {value}


def as_expected(r: Resolved) -> dict[str, Any]:
    return {
        "shelf": r.shelf,
        "include": r.include,
        "avoid": r.avoid,
        "prefer": r.prefer,
        "limit": r.limit,
        "nutrients": r.nutrients,
        "diet": r.diet,
        "fewerAdditives": r.fewer_additives,
        "notUnderstood": r.not_understood,
    }


def _mentions(said: list[str], phrase: str) -> bool:
    p = normalize(phrase)
    return any(p in normalize(s) or (normalize(s) and normalize(s) in p) for s in said)


@dataclass
class Score:
    tp: dict[str, int] = field(default_factory=lambda: dict.fromkeys(FIELDS, 0))
    fp: dict[str, int] = field(default_factory=lambda: dict.fromkeys(FIELDS, 0))
    fn: dict[str, int] = field(default_factory=lambda: dict.fromkeys(FIELDS, 0))
    nu_found: int = 0
    nu_total: int = 0
    exact: int = 0
    n: int = 0
    errors: int = 0
    latencies: list[float] = field(default_factory=list)
    misses: list[dict[str, Any]] = field(default_factory=list)

    def add(self, request: str, expected: dict[str, Any], got: dict[str, Any] | None, seconds: float) -> None:
        self.n += 1
        self.latencies.append(seconds)
        if got is None:
            self.errors += 1
            got = {"include": [], "avoid": [], "prefer": [], "limit": [], "nutrients": {}, "notUnderstood": []}
        wrong: dict[str, Any] = {}
        for f in FIELDS:
            want, have = items(f, expected.get(f)), items(f, got.get(f))
            self.tp[f] += len(want & have)
            self.fp[f] += len(have - want)
            self.fn[f] += len(want - have)
            if want != have:
                wrong[f] = {"expected": expected.get(f), "got": got.get(f)}
        for phrase in expected.get("notUnderstood", []):
            self.nu_total += 1
            self.nu_found += _mentions(got.get("notUnderstood", []), phrase)
        if not wrong:
            self.exact += 1
        else:
            self.misses.append({"request": request, **wrong})

    def report(self) -> dict[str, Any]:
        def ratio(a: int, b: int) -> float | None:
            return round(a / b, 3) if b else None

        lat = sorted(self.latencies)
        p95 = lat[min(len(lat) - 1, round(0.95 * (len(lat) - 1)))] if lat else None
        return {
            "requests": self.n,
            "errors": self.errors,
            "exact_match": ratio(self.exact, self.n),
            "fields": {
                f: {
                    "precision": ratio(self.tp[f], self.tp[f] + self.fp[f]),
                    "recall": ratio(self.tp[f], self.tp[f] + self.fn[f]),
                }
                for f in FIELDS
            },
            "not_understood_recall": ratio(self.nu_found, self.nu_total),
            "latency_s": {
                "median": round(statistics.median(lat), 2) if lat else None,
                "p95": round(p95, 2) if p95 is not None else None,
            },
        }


def evaluate(model: str, url: str, requests: list[dict[str, Any]], timeout: float) -> dict[str, Score]:
    vocabulary, _ = load_vocabulary()
    lookup = name_table(vocabulary.terms.values())
    client = OllamaInterpreter(url, model, timeout=timeout)
    scores = {"all": Score(), "held-out": Score()}
    try:
        client.interpret("warm-up: oats")  # load the model, so the first request's latency is not the load time
    except AskUnavailable as e:
        sys.exit(f"{model}: {e}")
    for i, case in enumerate(requests, 1):
        start = time.monotonic()
        try:
            got: dict[str, Any] | None = as_expected(resolve(client.interpret(case["request"]), lookup))
        except AskUnavailable:
            got = None
        seconds = time.monotonic() - start
        for name, score in scores.items():
            if name == "all" or case["split"] == name:
                score.add(case["request"], case["expected"], got, seconds)
        print(f"  {i:>2}/{len(requests)} {seconds:5.1f}s {case['request'][:60]}", file=sys.stderr)
    client.close()
    return scores


def _cell(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.2f}"


def markdown(model: str, reports: dict[str, dict[str, Any]]) -> str:
    rows = [f"**{model}**", "", "| Field | Precision | Recall | Held-out P | Held-out R |", "|---|---|---|---|---|"]
    a, h = reports["all"], reports["held-out"]
    for f in FIELDS:
        fa, fh = a["fields"][f], h["fields"][f]
        rows.append(
            f"| {f} | {_cell(fa['precision'])} | {_cell(fa['recall'])} | "
            f"{_cell(fh['precision'])} | {_cell(fh['recall'])} |"
        )
    rows.append(
        f"| not understood | n/a | {_cell(a['not_understood_recall'])} | n/a | {_cell(h['not_understood_recall'])} |"
    )
    rows += [
        "",
        f"Exact match: {_cell(a['exact_match'])} overall ({a['requests']} requests), "
        f"{_cell(h['exact_match'])} held-out ({h['requests']}). "
        f"Latency: median {a['latency_s']['median']} s, p95 {a['latency_s']['p95']} s. Errors: {a['errors']}.",
    ]
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", action="append", required=True, help="Model name; repeat to compare models")
    parser.add_argument("--url", default=get_settings().ollama_url, help="Ollama URL (default: OLLAMA_URL)")
    parser.add_argument("--split", choices=("all", "train", "held-out"), default="all")
    parser.add_argument("--timeout", type=float, default=60.0, help="Seconds per request (the API uses 20)")
    parser.add_argument("--misses", action="store_true", help="Also print every request that was not exact")
    parser.add_argument("--json", type=Path, help="Write the reports to this file")
    args = parser.parse_args(argv)

    requests = load_eval_set()
    if args.split != "all":
        requests = [r for r in requests if r["split"] == args.split]
    out: dict[str, Any] = {}
    for model in args.model:
        print(f"Evaluating {model} on {len(requests)} requests…", file=sys.stderr)
        scores = evaluate(model, args.url, requests, args.timeout)
        reports = {name: s.report() for name, s in scores.items()}
        out[model] = {**reports, "misses": scores["all"].misses}
        print(markdown(model, reports))
        if args.misses:
            print(json.dumps(scores["all"].misses, indent=1, ensure_ascii=False))
        print()
    if args.json:
        args.json.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
