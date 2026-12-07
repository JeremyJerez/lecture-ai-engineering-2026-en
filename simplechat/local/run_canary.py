"""Lecture 07 Advanced 2: simulate Blue/Green routing of the Lambda alias "live" locally.

Two copies of lambda/index.py are loaded with different environments, standing in for two
published Lambda versions. A weighted random choice per request stands in for the alias
routing_config. Every request runs the real handler against the real Gemini API, unless
--offline is given (fake Gemini responses, only for checking this script).

Run from the repository root, one stage at a time:
    python simplechat/local/run_canary.py canary   --stable 1 --weight 0.1
    python simplechat/local/run_canary.py switch   --to 2
    python simplechat/local/run_canary.py rollback --to 1
"""

import argparse
import io
import json
import random
import statistics
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from harness import FakeAws, OUT_DIR, gemini_env, install_fake_aws, invoke, load_gemini_key, load_handler, write_json  # noqa: E402

PROMPT = "Tell me the story of Momotaro in three lines."
STATE_FILE = OUT_DIR / "alias_state.json"


def version_envs(green_max_tokens: int) -> dict[str, dict[str, str]]:
    """Version 1 (Blue) is the Advanced 1 baseline; version 2 (Green) changes only max tokens."""
    return {"1": gemini_env(max_tokens=512), "2": gemini_env(max_tokens=green_max_tokens)}


def fake_urlopen(request, timeout=None):
    """Offline stand-in for the Gemini API that honors maxOutputTokens (script check only)."""
    payload = json.loads(request.data)
    limit = payload["generationConfig"]["maxOutputTokens"]
    truncated = limit < 40
    body = {"candidates": [{"content": {"role": "model", "parts": [{"text": "OFFLINE " * (4 if truncated else 12)}]},
                            "finishReason": "MAX_TOKENS" if truncated else "STOP"}],
            "usageMetadata": {"promptTokenCount": 13, "candidatesTokenCount": min(limit, 70)}}
    time.sleep(0.05)
    return io.BytesIO(json.dumps(body).encode("utf-8"))


def save_state(state: dict) -> None:
    """Persist the simulated alias configuration, like Terraform state for aws_lambda_alias.live."""
    OUT_DIR.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def route(state: dict, rng: random.Random) -> str:
    """Pick a version the way Lambda alias weighted routing does: one random draw per request."""
    for version, weight in state["additional_version_weights"].items():
        if rng.random() < weight:
            return version
    return state["function_version"]


def run_calls(handlers: dict, state: dict, count: int, rng: random.Random, pause: float) -> list[dict]:
    """Send `count` requests through the simulated alias and record one row per request."""
    rows, started = [], time.perf_counter()
    for index in range(count):
        version = route(state, rng)
        result = invoke(handlers[version], {"message": PROMPT, "conversationHistory": []})
        llm = result["llm"] or {}
        rows.append({"call": index + 1, "version": version, "status": result["status"],
                     "done_after_s": round(time.perf_counter() - started, 2),
                     "latency_ms": result["latency_ms"], "finish_reason": llm.get("stop_reason"),
                     "output_tokens": llm.get("output_tokens"), "max_output_tokens": llm.get("max_output_tokens"),
                     "answer": result["body"].get("response") or result["body"].get("error"),
                     "error_log": next((line for line in result["logs"] if line.startswith("Error:")), None)})
        print(f"  call {index + 1:>2}: v{version} HTTP {result['status']} {result['latency_ms']:>5} ms "
              f"finish={llm.get('stop_reason')} out={llm.get('output_tokens')}")
        time.sleep(pause)
    return rows


def summarize(rows: list[dict]) -> dict[str, dict]:
    """Per-version counts, errors, latency (first call per version excluded as warm-up), finish reasons."""
    summary = {}
    for version in sorted({row["version"] for row in rows}):
        mine = [row for row in rows if row["version"] == version]
        warm = [row["latency_ms"] for row in mine[1:]] or [row["latency_ms"] for row in mine]
        reasons: dict[str, int] = {}
        for row in mine:
            reasons[str(row["finish_reason"])] = reasons.get(str(row["finish_reason"]), 0) + 1
        summary[version] = {"count": len(mine), "http_200": sum(row["status"] == 200 for row in mine),
                            "errors": sum(row["status"] != 200 for row in mine),
                            "latency_avg_ms": round(statistics.mean(warm)), "latency_max_ms": max(warm),
                            "latency_samples": len(warm), "finish_reasons": reasons,
                            "truncated": reasons.get("MAX_TOKENS", 0)}
    return summary


def evaluate(summary: dict, blue: str, green: str) -> dict:
    """Apply the acceptance criteria agreed before the canary."""
    b, g = summary.get(blue), summary.get(green)
    if not b or not g:
        return {"decision": "insufficient data", "checks": {}}
    checks = {
        "zero_errors": g["errors"] == 0,
        "avg_latency_le_2x_blue": g["latency_avg_ms"] <= 2 * b["latency_avg_ms"],
        "max_latency_le_2x_blue": g["latency_max_ms"] <= 2 * b["latency_max_ms"],
        "no_truncation": g["truncated"] == 0,
    }
    return {"checks": checks, "decision": "promote Green" if all(checks.values()) else "roll back to Blue"}


def print_table(summary: dict) -> None:
    """Print the canary report table."""
    print("\n| Version | Calls | HTTP 200 | Errors | Avg ms (warm) | Max ms (warm) | finishReason | Truncated |")
    print("|---|---|---|---|---|---|---|---|")
    for version, s in summary.items():
        print(f"| {version} | {s['count']} | {s['http_200']} | {s['errors']} | {s['latency_avg_ms']} | "
              f"{s['latency_max_ms']} | {s['finish_reasons']} | {s['truncated']} |")


def stage_canary(args, handlers, rng) -> dict:
    """Route `weight` to the latest version; repeat batches until Green has min_green samples."""
    state = {"function_version": args.stable, "additional_version_weights": {args.latest: args.weight}}
    save_state(state)
    rows, batches = [], 0
    while batches < args.max_batches:
        batches += 1
        print(f"Batch {batches}: {args.calls} calls, {args.weight:.0%} to v{args.latest}")
        rows += run_calls(handlers, state, args.calls, rng, args.pause)
        if sum(row["version"] == args.latest for row in rows) >= args.min_green:
            break
    summary = summarize(rows)
    return {"stage": "canary", "alias": state, "batches": batches, "rows": rows, "summary": summary,
            "evaluation": evaluate(summary, args.stable, args.latest)}


def stage_point(args, handlers, rng, stage: str) -> dict:
    """Switch or roll back: point the alias at one version and verify every call reaches it."""
    state = {"function_version": args.to, "additional_version_weights": {}}
    save_state(state)
    rows = run_calls(handlers, state, args.calls, rng, args.pause)
    first_ok = next((row for row in rows if row["status"] == 200 and row["version"] == args.to), None)
    return {"stage": stage, "alias": state, "rows": rows, "summary": summarize(rows),
            "all_on_target": all(row["version"] == args.to for row in rows),
            "seconds_to_first_ok_on_target": first_ok["done_after_s"] if first_ok else None}


def parse_args():
    """Command-line options for the three stages."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["canary", "switch", "rollback"])
    parser.add_argument("--stable", default="1", help="Blue version for the canary")
    parser.add_argument("--latest", default="2", help="Green version (latest published)")
    parser.add_argument("--weight", type=float, default=0.1)
    parser.add_argument("--to", default="1", help="Target version for switch / rollback")
    parser.add_argument("--calls", type=int, default=30)
    parser.add_argument("--min-green", type=int, default=3)
    parser.add_argument("--max-batches", type=int, default=4)
    parser.add_argument("--green-max-tokens", type=int, default=16)
    parser.add_argument("--seed", type=int, default=20261207)
    parser.add_argument("--pause", type=float, default=4.0, help="Seconds between calls (Gemini free-tier rate limits)")
    parser.add_argument("--offline", action="store_true", help="Fake Gemini responses; checks this script only")
    return parser.parse_args()


def main() -> None:
    """Run one stage and save its results."""
    args = parse_args()
    install_fake_aws(FakeAws("offline-key" if args.offline else load_gemini_key()))
    if args.offline:
        urllib.request.urlopen = fake_urlopen
    handlers = {version: load_handler(f"v{version}", env) for version, env in version_envs(args.green_max_tokens).items()}
    rng = random.Random(args.seed)
    result = stage_canary(args, handlers, rng) if args.stage == "canary" else stage_point(args, handlers, rng, args.stage)
    result.update(offline=args.offline, seed=args.seed, prompt=PROMPT, green_max_tokens=args.green_max_tokens)
    print_table(result["summary"])
    if "evaluation" in result:
        print(f"\nChecks: {result['evaluation']['checks']}\nRecommendation: {result['evaluation']['decision']}")
    suffix = "_offline" if args.offline else ""
    print(f"Saved: {write_json(f'advanced2_{args.stage}{suffix}.json', result)}")


if __name__ == "__main__":
    main()
