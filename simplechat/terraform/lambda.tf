# ------------------------------------------------------------
# Application backend: AWS Lambda (lambda/index.py)
# ------------------------------------------------------------
locals {
  chat_function_name = "${var.project_name}-chat"
}

# Execution role assumed by Lambda
data "aws_iam_policy_document" "lambda_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "chat_lambda" {
  name               = "${var.project_name}-chat-lambda-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json
}

# Permission to write logs to CloudWatch Logs (AWS-managed policy)
resource "aws_iam_role_policy_attachment" "chat_lambda_basic" {
  role       = aws_iam_role.chat_lambda.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# Permission to invoke the Bedrock model
data "aws_iam_policy_document" "chat_lambda_bedrock" {
  statement {
    actions = [
      "bedrock:InvokeModel",
      "bedrock:InvokeModelWithResponseStream",
    ]
    resources = ["*"]
  }

  # Permission to assume the shared Bedrock role, temporarily used for Lecture 07.
  dynamic "statement" {
    for_each = var.shared_bedrock_role_arn == "" ? [] : [var.shared_bedrock_role_arn]
    content {
      actions   = ["sts:AssumeRole"]
      resources = [statement.value]
    }
  }
}

resource "aws_iam_role_policy" "chat_lambda_bedrock" {
  name   = "bedrock-invoke"
  role   = aws_iam_role.chat_lambda.id
  policy = data.aws_iam_policy_document.chat_lambda_bedrock.json
}

# ---------- Lecture 07 Advanced 1: Gemini API key from Secrets Manager ----------
# The secret is created with the AWS CLI. Terraform reads only its metadata (the ARN),
# so the key itself never appears in the plan or the state.
data "aws_secretsmanager_secret" "gemini" {
  count = var.llm_provider == "gemini" ? 1 : 0
  name  = var.gemini_secret_name
}

data "aws_iam_policy_document" "chat_lambda_gemini_secret" {
  count = var.llm_provider == "gemini" ? 1 : 0

  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [data.aws_secretsmanager_secret.gemini[0].arn]
  }
}

resource "aws_iam_role_policy" "chat_lambda_gemini_secret" {
  count = var.llm_provider == "gemini" ? 1 : 0

  name   = "gemini-secret-read"
  role   = aws_iam_role.chat_lambda.id
  policy = data.aws_iam_policy_document.chat_lambda_gemini_secret[0].json
}

# Manage the log group in Terraform and set its retention period.
# A log group created automatically by Lambda would remain after terraform destroy.
resource "aws_cloudwatch_log_group" "chat_lambda" {
  name              = "/aws/lambda/${local.chat_function_name}"
  retention_in_days = var.log_retention_days
}

# Package the lambda/ directory as a ZIP archive.
data "archive_file" "chat_lambda" {
  type        = "zip"
  source_dir  = "${path.module}/../lambda"
  output_path = "${path.module}/.build/chat_lambda.zip"
  excludes    = ["__pycache__"]
}

resource "aws_lambda_function" "chat" {
  function_name = local.chat_function_name
  role          = aws_iam_role.chat_lambda.arn

  runtime     = "python3.14"
  handler     = "index.lambda_handler"
  timeout     = var.lambda_timeout_seconds
  memory_size = 128

  filename         = data.archive_file.chat_lambda.output_path
  source_code_hash = data.archive_file.chat_lambda.output_base64sha256

  # Advanced 2: publish an immutable version on every change so the live alias can route to it
  publish = var.enable_blue_green

  environment {
    variables = {
      MODEL_ID                = var.model_id
      SHARED_BEDROCK_ROLE_ARN = var.shared_bedrock_role_arn
      LLM_PROVIDER            = var.llm_provider
      MAX_OUTPUT_TOKENS       = tostring(var.max_output_tokens)
      GEMINI_SECRET_ARN       = try(data.aws_secretsmanager_secret.gemini[0].arn, "")
    }
  }

  lifecycle {
    precondition {
      condition     = (var.llm_provider == "gemini") == startswith(var.model_id, "gemini-")
      error_message = "model_id must be a Gemini model name (gemini-...) when llm_provider = \"gemini\", and a Bedrock model ID otherwise."
    }
  }

  depends_on = [
    aws_iam_role_policy_attachment.chat_lambda_basic,
    aws_iam_role_policy.chat_lambda_bedrock,
    aws_iam_role_policy.chat_lambda_gemini_secret,
    aws_cloudwatch_log_group.chat_lambda,
  ]
}
