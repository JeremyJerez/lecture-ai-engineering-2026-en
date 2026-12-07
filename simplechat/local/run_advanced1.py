"""Lecture 07 Advanced 1: run lambda_handler locally against the real Gemini API.

Run from the repository root:
    python simplechat/local/run_advanced1.py

AWS is faked (see harness.py). Gemini calls are real and use only harmless prompts.
Results go to simplechat/local/out/advanced1_results.json.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from harness import FakeAws, gemini_env, install_fake_aws, invoke, load_gemini_key, load_handler, write_json  # noqa: E402

FIRST_PROMPT = "Tell me the story of Momotaro in three lines."
FOLLOW_UP = "Who were Momotaro's three animal companions? Answer in one line."


def record(name: str, result: dict) -> dict:
    """Keep what the write-up needs and print a one-line summary."""
    llm = result["llm"] or {}
    row = {"test": name, "status": result["status"], "latency_ms": result["latency_ms"],
           "finish_reason": llm.get("stop_reason"), "input_tokens": llm.get("input_tokens"),
           "output_tokens": llm.get("output_tokens"), "thinking_tokens": llm.get("thinking_tokens"),
           "model": llm.get("model"), "response": result["body"].get("response") or result["body"].get("error"),
           "history_roles": [m["role"] for m in result["body"].get("conversationHistory", [])],
           "log_lines": [line for line in result["logs"] if line.startswith(("Using model", "LLM result", "Error", "Bad request"))]}
    print(f"{name}: HTTP {row['status']} {row['latency_ms']} ms finish={row['finish_reason']} "
          f"in={row['input_tokens']} out={row['output_tokens']} thinking={row['thinking_tokens']}")
    return row


def run_gemini_tests(fake: FakeAws) -> list[dict]:
    """(a) single prompt, (b) two-turn follow-up, (c) invalid payloads, (d) unknown model."""
    handler = load_handler("gemini", gemini_env())
    first = invoke(handler, {"message": FIRST_PROMPT, "conversationHistory": []})
    rows = [record("a_single_prompt", first)]
    history = first["body"].get("conversationHistory", [])
    rows.append(record("b_follow_up", invoke(handler, {"message": FOLLOW_UP, "conversationHistory": history})))
    calls_before = len(fake.calls)
    rows.append(record("c1_body_not_json", invoke(handler, "this is not json")))
    rows.append(record("c2_missing_message", invoke(handler, {"conversationHistory": []})))
    rows.append(record("c3_bad_history_role", invoke(handler, {"message": "hi", "conversationHistory": [{"role": "system", "content": "x"}]})))
    rows[-1]["aws_calls_during_c"] = len(fake.calls) - calls_before
    bad_model = load_handler("gemini_bad_model", gemini_env(model_id="gemini-model-that-does-not-exist"))
    rows.append(record("d_unknown_model", invoke(bad_model, {"message": FIRST_PROMPT, "conversationHistory": []})))
    return rows


def run_bedrock_regression() -> dict:
    """(e) Bedrock path with a FAKE Nova response, only to check that the default path still parses."""
    handler = load_handler("bedrock", {"LLM_PROVIDER": "bedrock", "MODEL_ID": "us.amazon.nova-lite-v1:0",
                                       "MAX_OUTPUT_TOKENS": "512", "SHARED_BEDROCK_ROLE_ARN": ""})
    return record("e_bedrock_path_FAKE", invoke(handler, {"message": "hello", "conversationHistory": []}))


def main() -> None:
    """Run all tests and save the results."""
    fake = FakeAws(load_gemini_key())
    install_fake_aws(fake)
    rows = run_gemini_tests(fake)
    rows.append(run_bedrock_regression())
    secret_reads = fake.calls.count("secretsmanager:GetSecretValue")
    print(f"Secrets Manager reads across all Gemini handler instances: {secret_reads} (one per loaded instance)")
    print(f"Saved: {write_json('advanced1_results.json', {'tests': rows, 'fake_aws_calls': fake.calls})}")


if __name__ == "__main__":
    main()
