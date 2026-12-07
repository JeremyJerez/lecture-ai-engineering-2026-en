# lambda/index.py
import json
import os
import re  # 正規表現モジュールをインポート
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError


# Lambda コンテキストからリージョンを抽出する関数
def extract_region_from_arn(arn):
    # ARN 形式: arn:aws:lambda:region:account-id:function:function-name
    match = re.search('arn:aws:lambda:([^:]+):', arn)
    if match:
        return match.group(1)
    return "us-east-1"  # デフォルト値

# グローバル変数としてクライアントを初期化（初期値）
bedrock_client = None
bedrock_region = None

# モデルID
MODEL_ID = os.environ.get("MODEL_ID", "us.amazon.nova-lite-v1:0")

# ------------------------------------------------------------
# LLM provider selection (Lecture 07 Advanced 1).
# "bedrock" (default) keeps the original behavior. "gemini" calls the Gemini API
# with the key stored in AWS Secrets Manager (GEMINI_SECRET_ARN).
# ------------------------------------------------------------
SUPPORTED_PROVIDERS = ("bedrock", "gemini")
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "bedrock").strip().lower()
if LLM_PROVIDER not in SUPPORTED_PROVIDERS:
    raise ValueError(f"LLM_PROVIDER must be one of {SUPPORTED_PROVIDERS}, got {LLM_PROVIDER!r}")


def read_max_output_tokens():
    """Read MAX_OUTPUT_TOKENS (1-8192, default 512) and fail fast on invalid values."""
    value = int(os.environ.get("MAX_OUTPUT_TOKENS", "512"))
    if not 1 <= value <= 8192:
        raise ValueError(f"MAX_OUTPUT_TOKENS must be between 1 and 8192, got {value}")
    return value


MAX_OUTPUT_TOKENS = read_max_output_tokens()
TEMPERATURE = 0.7
TOP_P = 0.9

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
GEMINI_SECRET_ARN = os.environ.get("GEMINI_SECRET_ARN", "")
GEMINI_TIMEOUT_SECONDS = 25  # API Gateway gives up after 29 s, so stop waiting before that
GEMINI_MODEL_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")
gemini_api_key = None  # cached for the lifetime of this Lambda instance

# ------------------------------------------------------------
# 共有の Bedrock への切り替え
# 第 7 回の授業のための一時的な仕組み。最終課題などでは利用不可。
# 共有のロールは宿題提出期限のあとに消える。
#
# 自分のアカウントで Bedrock がまだ使えない（アカウントの確認中、または 1 日の
# トークン数の枠が 0）ときだけ、運営のアカウントにある共有のロールを引き受けて、
# そちらの Bedrock を呼ぶ。使えるのは Amazon Nova のモデルだけ。
# ------------------------------------------------------------
SHARED_BEDROCK_ROLE_ARN = os.environ.get("SHARED_BEDROCK_ROLE_ARN", "")
use_shared_bedrock = False   # 一度切り替えたら、この Lambda が動いている間は共有のほうを使う
shared_bedrock_client = None
shared_bedrock_expiration = None


class LlmError(Exception):
    """A failure while calling the LLM provider. Details go to the logs only."""


def cannot_use_own_bedrock(error):
    # 自分のアカウントの Bedrock が使えないことを表すエラーかどうか
    if not isinstance(error, ClientError):
        return False
    code = error.response.get("Error", {}).get("Code", "")
    message = error.response.get("Error", {}).get("Message", "")
    return ((code == "AccessDeniedException" and "being verified" in message)
            or (code == "ThrottlingException" and "tokens per day" in message))


def get_shared_bedrock_client():
    # 共有のロールを引き受け、その一時的な認証情報で Bedrock のクライアントを作る。
    # 認証情報は 1 時間で切れるので、残りが 5 分を切ったら作り直す
    global shared_bedrock_client, shared_bedrock_expiration
    now = datetime.now(timezone.utc)
    if shared_bedrock_client is None or shared_bedrock_expiration - now < timedelta(minutes=5):
        sts = boto3.client('sts', region_name=bedrock_region)
        credentials = sts.assume_role(
            RoleArn=SHARED_BEDROCK_ROLE_ARN,
            RoleSessionName="simplechat-shared-bedrock"
        )["Credentials"]
        shared_bedrock_client = boto3.client(
            'bedrock-runtime',
            region_name=bedrock_region,
            aws_access_key_id=credentials["AccessKeyId"],
            aws_secret_access_key=credentials["SecretAccessKey"],
            aws_session_token=credentials["SessionToken"]
        )
        shared_bedrock_expiration = credentials["Expiration"]
    return shared_bedrock_client


def invoke_bedrock(**kwargs):
    # まず自分のアカウントの Bedrock を呼び、使えないときだけ共有のほうに切り替える
    global use_shared_bedrock
    if not use_shared_bedrock:
        try:
            return bedrock_client.invoke_model(**kwargs)
        except ClientError as error:
            if not SHARED_BEDROCK_ROLE_ARN or not cannot_use_own_bedrock(error):
                raise
            print("This account cannot use Bedrock yet:", error.response["Error"]["Code"])
            print("Switching to the shared Bedrock role (temporary, for lecture 7):", SHARED_BEDROCK_ROLE_ARN)
            use_shared_bedrock = True
    return get_shared_bedrock_client().invoke_model(**kwargs)

# 1 回のリクエストで受け付ける量の上限（Bedrock の料金が増えすぎないようにする）
MAX_MESSAGE_CHARS = 4000     # 1 つのメッセージの文字数
MAX_HISTORY_MESSAGES = 20    # モデルに送る会話の履歴の数（古いものから捨てる）

# 画面に返す HTTP ヘッダー（CORS）
RESPONSE_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token",
    "Access-Control-Allow-Methods": "OPTIONS,POST"
}


# リクエストの内容に誤りがあるときに使う例外（400 を返す）
class BadRequest(Exception):
    pass


def make_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": RESPONSE_HEADERS,
        "body": json.dumps(body)
    }


# リクエストボディを確かめ、メッセージと会話履歴を取り出す
def parse_request(event):
    try:
        body = json.loads(event.get('body') or '')
    except json.JSONDecodeError:
        raise BadRequest("request body must be JSON")
    if not isinstance(body, dict):
        raise BadRequest("request body must be a JSON object")

    message = body.get('message')
    if not isinstance(message, str) or not message.strip():
        raise BadRequest("message must be a non-empty string")
    if len(message) > MAX_MESSAGE_CHARS:
        raise BadRequest(f"message must be at most {MAX_MESSAGE_CHARS} characters")

    conversation_history = body.get('conversationHistory', [])
    if not isinstance(conversation_history, list):
        raise BadRequest("conversationHistory must be a list")
    for msg in conversation_history:
        if (not isinstance(msg, dict)
                or msg.get("role") not in ("user", "assistant")
                or not isinstance(msg.get("content"), str)
                or len(msg["content"]) > MAX_MESSAGE_CHARS):
            raise BadRequest("conversationHistory has an invalid message")

    # 新しいほうから MAX_HISTORY_MESSAGES 件だけ使う。
    # 会話はユーザーの発言から始める必要があるので、先頭の assistant は捨てる
    history = conversation_history[-MAX_HISTORY_MESSAGES:]
    while history and history[0]["role"] != "user":
        history = history[1:]

    return message, history


def init_clients(context):
    """Set the region from the invoked ARN and create the Bedrock client once per instance."""
    global bedrock_client, bedrock_region
    if bedrock_region is None:
        bedrock_region = extract_region_from_arn(context.invoked_function_arn)
    if LLM_PROVIDER == "bedrock" and bedrock_client is None:
        # 再試行は 1 回まで（共有の Bedrock に切り替えるまでに、長く待たせないため）
        bedrock_client = boto3.client('bedrock-runtime', region_name=bedrock_region,
                                      config=Config(retries={"mode": "standard", "max_attempts": 2}))
        print(f"Initialized Bedrock client in region: {bedrock_region}")


def call_bedrock(messages):
    """Call Bedrock (Nova) and return {"text", "stop_reason", "input_tokens", "output_tokens"}."""
    # Nova Liteモデル用のリクエストペイロードを構築（会話履歴を含める）
    request_payload = {
        "messages": [{"role": msg["role"], "content": [{"text": msg["content"]}]} for msg in messages],
        "inferenceConfig": {
            "maxTokens": MAX_OUTPUT_TOKENS,
            "stopSequences": [],
            "temperature": TEMPERATURE,
            "topP": TOP_P
        }
    }
    # ensure_ascii=False：日本語を \uXXXX ではなく、読める文字のままログに書く
    print("Calling Bedrock invoke_model API with payload:", json.dumps(request_payload, ensure_ascii=False))
    # invoke_model APIを呼び出し（自分のアカウントで使えないときは、共有の Bedrock を使う）
    response = invoke_bedrock(modelId=MODEL_ID, body=json.dumps(request_payload), contentType="application/json")
    response_body = json.loads(response['body'].read())
    print("Bedrock response:", json.dumps(response_body, default=str, ensure_ascii=False))

    content = ((response_body.get('output') or {}).get('message') or {}).get('content')
    if not content:
        raise LlmError("No response content from the model")
    usage = response_body.get("usage") or {}
    return {"text": content[0].get("text", ""), "stop_reason": response_body.get("stopReason"),
            "input_tokens": usage.get("inputTokens"), "output_tokens": usage.get("outputTokens")}


def to_gemini_contents(messages):
    """Convert the frontend history (user/assistant, content) to Gemini contents (user/model, parts)."""
    role_map = {"user": "user", "assistant": "model"}
    return [{"role": role_map[msg["role"]], "parts": [{"text": msg["content"]}]} for msg in messages]


def get_gemini_api_key():
    """Read the Gemini API key from Secrets Manager once and cache it. Never log the key."""
    global gemini_api_key
    if gemini_api_key is None:
        if not GEMINI_SECRET_ARN:
            raise LlmError("GEMINI_SECRET_ARN is not set")
        client = boto3.client("secretsmanager", region_name=bedrock_region)
        secret = client.get_secret_value(SecretId=GEMINI_SECRET_ARN)["SecretString"].strip()
        if not secret:
            raise LlmError("The Gemini API key secret is empty")
        gemini_api_key = secret
    return gemini_api_key


def post_gemini(payload):
    """POST a generateContent request and return the parsed JSON body."""
    if not GEMINI_MODEL_PATTERN.match(MODEL_ID):
        raise LlmError("MODEL_ID is not a valid Gemini model name")
    url = f"{GEMINI_API_BASE}/{urllib.parse.quote(MODEL_ID)}:generateContent"
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": get_gemini_api_key()})
    try:
        with urllib.request.urlopen(request, timeout=GEMINI_TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        # One line, so CloudWatch keeps the whole error in a single log event
        detail = " ".join(error.read().decode("utf-8", "replace").split())[:500]
        raise LlmError(f"Gemini HTTP {error.code}: {detail}") from None
    except (urllib.error.URLError, TimeoutError) as error:
        raise LlmError(f"Gemini request failed: {error}") from None


def call_gemini(messages):
    """Call Gemini generateContent and return the same dict shape as call_bedrock."""
    payload = {
        "contents": to_gemini_contents(messages),
        "generationConfig": {"maxOutputTokens": MAX_OUTPUT_TOKENS, "temperature": TEMPERATURE, "topP": TOP_P},
    }
    print("Calling Gemini generateContent with payload:", json.dumps(payload, ensure_ascii=False))
    response_body = post_gemini(payload)
    print("Gemini response:", json.dumps(response_body, ensure_ascii=False))

    candidates = response_body.get("candidates") or []
    if not candidates:
        raise LlmError(f"No candidates from Gemini (promptFeedback={response_body.get('promptFeedback')})")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
    if not text:
        raise LlmError(f"No response text from Gemini (finishReason={candidates[0].get('finishReason')})")
    usage = response_body.get("usageMetadata") or {}
    return {"text": text, "stop_reason": candidates[0].get("finishReason"),
            "input_tokens": usage.get("promptTokenCount"), "output_tokens": usage.get("candidatesTokenCount"),
            "thinking_tokens": usage.get("thoughtsTokenCount")}


def generate_answer(messages):
    """Call the configured provider, then log one structured summary line for evaluation."""
    started = time.perf_counter()
    result = call_gemini(messages) if LLM_PROVIDER == "gemini" else call_bedrock(messages)
    summary = {key: value for key, value in result.items() if key != "text"}
    summary.update(provider=LLM_PROVIDER, model=MODEL_ID, max_output_tokens=MAX_OUTPUT_TOKENS,
                   latency_ms=round((time.perf_counter() - started) * 1000))
    print("LLM result:", json.dumps(summary))
    return result["text"]


def lambda_handler(event, context):
    try:
        # コンテキストから実行リージョンを取得し、クライアントを初期化
        init_clients(context)

        # event には、ログインのトークン（Authorization ヘッダー）やメールアドレスが
        # 含まれるため、ログにはそのまま書かない

        # リクエストボディの解析
        message, conversation_history = parse_request(event)

        print("Processing message:", message)
        print("Using model:", MODEL_ID, "via", LLM_PROVIDER)

        # 会話履歴にユーザーメッセージを追加し、モデルに渡す
        messages = conversation_history.copy()
        messages.append({"role": "user", "content": message})
        assistant_response = generate_answer(messages)

        # アシスタントの応答を会話履歴に追加
        messages.append({"role": "assistant", "content": assistant_response})

        # 成功レスポンスの返却（画面との契約は変えない）
        return make_response(200, {
            "success": True,
            "response": assistant_response,
            "conversationHistory": messages
        })

    except BadRequest as error:
        print("Bad request:", str(error))
        return make_response(400, {
            "success": False,
            "error": str(error)
        })

    except Exception as error:
        # 詳しい内容はログにだけ書く（ロールの ARN などを画面に返さない）
        print("Error:", str(error))
        return make_response(500, {
            "success": False,
            "error": "Internal server error"
        })
