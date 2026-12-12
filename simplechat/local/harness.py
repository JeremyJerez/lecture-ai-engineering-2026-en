"""Local harness for simplechat/lambda/index.py (Lecture 07 simulation).

This folder is outside simplechat/lambda/, so Terraform's archive_file never packages it.
AWS is never called: boto3 and botocore are replaced with small fakes before index.py is
imported. The Gemini API is called for real with GEMINI_API_KEY from the repository's .env.
"""

import contextlib
import importlib.util
import io
import json
import os
import sys
import time
import types
from pathlib import Path
from types import SimpleNamespace

LOCAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = LOCAL_DIR.parents[1]
HANDLER_PATH = LOCAL_DIR.parent / "lambda" / "index.py"
OUT_DIR = LOCAL_DIR / "out"
FAKE_CONTEXT = SimpleNamespace(invoked_function_arn="arn:aws:lambda:us-east-1:000000000000:function:simplechat-chat")
FAKE_SECRET_ARN = "arn:aws:secretsmanager:us-east-1:000000000000:secret:simplechat/gemini-api-key-LOCAL"


class FakeAws:
    """Records fake AWS calls so tests can assert on them (for example, secret caching)."""

    def __init__(self, gemini_key: str):
        self._gemini_key = gemini_key
        self.calls: list[str] = []

    def client(self, service: str, **_kwargs):
        """Return a fake client for the services index.py uses."""
        self.calls.append(f"client:{service}")
        if service == "secretsmanager":
            return SimpleNamespace(get_secret_value=self._get_secret_value)
        if service == "bedrock-runtime":
            return SimpleNamespace(invoke_model=self._invoke_model)
        raise AssertionError(f"Unexpected AWS service in local test: {service}")

    def _get_secret_value(self, SecretId: str):  # noqa: N803 - matches the boto3 signature
        self.calls.append("secretsmanager:GetSecretValue")
        if SecretId != FAKE_SECRET_ARN:
            raise AssertionError("index.py asked for an unexpected secret")
        return {"SecretString": self._gemini_key}

    def _invoke_model(self, **kwargs):
        """Return a canned Nova-shaped response. This is fake data, used only to check parsing."""
        self.calls.append("bedrock:InvokeModel")
        request = json.loads(kwargs["body"])
        body = {"output": {"message": {"role": "assistant", "content": [{"text": "FAKE NOVA ANSWER"}]}},
                "stopReason": "end_turn",
                "usage": {"inputTokens": 10, "outputTokens": 4, "totalTokens": 14},
                "echo_max_tokens": request["inferenceConfig"]["maxTokens"]}
        return {"body": io.BytesIO(json.dumps(body).encode("utf-8"))}


def install_fake_aws(fake: FakeAws) -> None:
    """Put fake boto3 / botocore modules into sys.modules before index.py is imported."""
    boto3 = types.ModuleType("boto3")
    boto3.client = fake.client
    config_module = types.ModuleType("botocore.config")
    config_module.Config = lambda **kwargs: SimpleNamespace(**kwargs)
    exceptions_module = types.ModuleType("botocore.exceptions")

    class ClientError(Exception):
        def __init__(self, response=None, operation_name=""):
            super().__init__(operation_name)
            self.response = response or {}

    exceptions_module.ClientError = ClientError
    botocore = types.ModuleType("botocore")
    sys.modules.update({"boto3": boto3, "botocore": botocore,
                        "botocore.config": config_module, "botocore.exceptions": exceptions_module})


def load_gemini_key() -> str:
    """Read GEMINI_API_KEY from the environment or the repository's .env. Never print it."""
    key = os.environ.get("GEMINI_API_KEY", "")
    env_file = REPO_ROOT / ".env"
    if not key and env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("GEMINI_API_KEY="):
                key = line.split("=", 1)[1].strip()
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set (environment or .env)")
    return key


def load_handler(name: str, env: dict[str, str]):
    """Import index.py as a separate module with its own env, like a separate Lambda version.

    Each loaded module has its own globals (clients, cached secret), so two versions do not
    share warm state.
    """
    saved = {key: os.environ.get(key) for key in env}
    os.environ.update(env)
    try:
        spec = importlib.util.spec_from_file_location(f"simplechat_index_{name}", HANDLER_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    return module


def gemini_env(model_id: str = "gemini-3.5-flash-lite", max_tokens: int = 512) -> dict[str, str]:
    """Environment that terraform would set for the Gemini provider."""
    return {"LLM_PROVIDER": "gemini", "MODEL_ID": model_id, "MAX_OUTPUT_TOKENS": str(max_tokens),
            "GEMINI_SECRET_ARN": FAKE_SECRET_ARN, "SHARED_BEDROCK_ROLE_ARN": ""}


def make_event(body) -> dict:
    """Build the API Gateway proxy event that index.py receives."""
    return {"body": body if isinstance(body, str) else json.dumps(body)}


def invoke(module, body) -> dict:
    """Call lambda_handler, capture its log lines, and measure wall-clock latency."""
    logs = io.StringIO()
    started = time.perf_counter()
    with contextlib.redirect_stdout(logs):
        response = module.lambda_handler(make_event(body), FAKE_CONTEXT)
    latency_ms = round((time.perf_counter() - started) * 1000)
    log_lines = logs.getvalue().splitlines()
    summary = next((json.loads(line.split(":", 1)[1]) for line in log_lines if line.startswith("LLM result:")), None)
    return {"status": response["statusCode"], "body": json.loads(response["body"]), "latency_ms": latency_ms,
            "llm": summary, "logs": log_lines}


def write_json(name: str, data) -> Path:
    """Save results under simplechat/local/out/ (ignored by Git)."""
    OUT_DIR.mkdir(exist_ok=True)
    path = OUT_DIR / name
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
