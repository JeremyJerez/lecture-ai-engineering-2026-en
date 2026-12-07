# Lecture 07 answers

> **Environment note.** My corporate laptop blocks Codespaces and the Terraform provider registry, so I could not deploy to AWS this week. I ran the Lambda handler locally against the real Gemini API, with AWS calls replaced by test stubs (`simplechat/local/`). Plan lines below are the values I expect, not captured output. The code and Terraform are ready to apply unchanged on a personal machine or in Codespaces; both new features are off by default, so the exercise still plans 36 resources.

## Exercise

<!-- Leave unfinished steps blank. Omit account IDs, emails, tokens, passwords and public app URLs. The STS ARN includes your email. Copy plan excerpts using the redacted command from STEP 3 item 5. -->

Not run yet (needs AWS access, see the note at the top). Planned on a personal machine or in Codespaces.

- STEP 3 final plan line — not run (expected `Plan: 36 to add, 0 to change, 0 to destroy.` for one email; the defaults `llm_provider = "bedrock"` and `enable_blue_green = false` add no resources)
- STEP 3 block from `# aws_lambda_function.chat will be created` through the closing brace — not run

```text
(not run)
```

- STEP 4 final apply line — not run
- STEP 4 `cloudfront_distribution_id` — not run
- STEP 5 unauthenticated API result (first curl line) — not run (expected `HTTP/2 401`, returned by the Cognito authorizer before Lambda runs)
- STEP 5 Lambda logs (filtered using the command in the exercise) — not run

```text
(not run)
```

- Observations and questions — The new code adds three environment variables to the Lambda (`LLM_PROVIDER`, `MAX_OUTPUT_TOKENS`, `GEMINI_SECRET_ARN`). On a fresh deployment this changes no resource count. On a deployment made with the original code, the first plan would show `aws_lambda_function.chat` updated in place.

## Homework

<!-- Proceed in order and submit what you complete. -->

- Progress (Basic / Implementation / Advanced 1 / Advanced 2) — Basic: analysis only (no deployment). Implementation: planned, not run. Advanced 1: done, run locally against the real Gemini API. Advanced 2: Terraform written; canary and rollback run locally against the real Gemini API with three approval checkpoints. Drift (2-1 step 7) needs a real deployment.
- Work performed — I designed the approach and specified it to an AI coding assistant: a Gemini provider in `simplechat/lambda/index.py` using only the standard library (`urllib.request`), the API key read from Secrets Manager and cached, the frontend's `conversationHistory` contract unchanged, and AWS stubbed only in a separate test runner outside the Lambda folder so it never ends up in the zip. I also specified the Terraform for the secret (metadata only, `GetSecretValue` scoped to one ARN) and for the Blue/Green alias, the three test cases for Advanced 1, the acceptance criteria and minimum-sample rule for Green, and the truncation scenario for the canary. The assistant wrote the code to that specification and ran the tests; I reviewed the results and made the decisions at each checkpoint.
- Basic results (operation, access, architecture and monthly estimate) — see the subsections below. The operational numbers come from the local Gemini runs, not from Lambda logs.
- Where you used AI and what you verified yourself — I used an AI coding assistant (Kiro) to write the code, Terraform and test runner from my specification, to run the tests, and to draft this file. My part: the design and requirements above, choosing Gemini and the Green change, setting the acceptance criteria before the canary, and approving or rejecting at each of the three checkpoints after reading the reports. Checked by running: the test results in the tables below, a syntax check of the `.tf` files, and the repository tests (`pytest`, 30 passed). Still to check on a real deployment: `terraform validate` and `plan`.
- Observations and questions — see each level.

### Basic (analysis without a deployment)

**Who can do what** (read from `simplechat/terraform/*.tf`, not tested against a deployment):

| Action | Who | How it is enforced |
|---|---|---|
| Load the page (HTML/JS/CSS) | Anyone with the CloudFront URL | CloudFront serves the S3 bucket through Origin Access Control. The bucket blocks public access (`block_public_acls`, `block_public_policy`, `restrict_public_buckets`), so the files are reachable only through CloudFront, which redirects HTTP to HTTPS |
| Call `POST /chat` | Only signed-in users with a valid Cognito ID token | `aws_api_gateway_method.chat_post` uses the `COGNITO_USER_POOLS` authorizer; without the token API Gateway returns 401 and Lambda does not run |
| Sign up | Nobody | `allow_admin_create_user_only = true`; only the addresses in `allowed_emails` are created by Terraform (`aws_cognito_user.allowed`) |
| Call Bedrock / read the Gemini secret | Only the Lambda's IAM role | `bedrock:InvokeModel*` on the role; in Advanced 1, `secretsmanager:GetSecretValue` on that one secret ARN |

**Architecture roles mapped to resource addresses** (what `terraform state list` should show; derived from the `.tf` files, for one email and two hashed frontend assets = 36):

| Role | Resources |
|---|---|
| CDN | `aws_cloudfront_distribution.website`, `aws_cloudfront_origin_access_control.website` |
| Static files | `aws_s3_bucket.website`, `aws_s3_bucket_public_access_block.website`, `aws_s3_bucket_cors_configuration.website`, `aws_s3_bucket_policy.website`, `aws_s3_object.frontend["..."]` (one per hashed asset), `aws_s3_object.index_html`, `aws_s3_object.config_js` |
| Sign-in | `aws_cognito_user_pool.chatbot`, `aws_cognito_user_pool_client.chatbot`, `aws_cognito_user.allowed[0]` |
| API entry | `aws_api_gateway_rest_api.chatbot`, `aws_api_gateway_resource.chat`, `aws_api_gateway_authorizer.cognito`, `aws_api_gateway_method.chat_post`, `aws_api_gateway_integration.chat_post`, `aws_api_gateway_method.options["root"/"chat"]`, `aws_api_gateway_integration.options[...]`, `aws_api_gateway_method_response.options[...]`, `aws_api_gateway_integration_response.options[...]`, `aws_api_gateway_gateway_response.cors["DEFAULT_4XX"/"DEFAULT_5XX"]`, `aws_api_gateway_deployment.chatbot`, `aws_api_gateway_stage.prod`, `aws_lambda_permission.api_gateway` |
| Request handling | `aws_lambda_function.chat`, `aws_iam_role.chat_lambda`, `aws_iam_role_policy_attachment.chat_lambda_basic` |
| Answers | `aws_iam_role_policy.chat_lambda_bedrock` (Bedrock permission; the model is the `MODEL_ID` environment variable) |
| Logs | `aws_cloudwatch_log_group.chat_lambda` |

The state bucket is created by `setup-state-bucket.sh`, not by Terraform, so it is not in `terraform state list`.

**Monthly inference estimate** (estimate only). Assumed usage: 100 users × 10 questions × 20 days = 20,000 calls. Per-call tokens come from my real Gemini runs, because Nova was not called; Nova uses a different tokenizer, so its real counts will differ.

| Scenario (per call) | Nova Lite (~$0.06 / ~$0.24 per 1M in/out) | Nova Micro (~$0.035 / ~$0.14) | Gemini 3.5 Flash-Lite paid tier ($0.30 / $2.50) |
|---|---|---|---|
| Single question: 13 in, 73 out (test a) | 20,000 × (13 × 0.06 + 73 × 0.24) / 10⁶ = **$0.37** | **$0.21** | **$3.73** |
| Ongoing chat, history included: about 500 in, 100 out (assumed; test b already had 104 in) | **$1.08** | **$0.63** | **$8.00** |

- Formula: calls × (input tokens × input rate + output tokens × output rate). Gemini output pricing includes thinking tokens; my runs reported no thinking tokens.
- Sources, checked 2026-12-06: Gemini prices from Google's pricing page (https://aistudio.google.com/docs/pricing, the Free Tier is free of charge but inputs may be used to improve Google's products). Nova prices are approximate figures from the AWS blog "Prompting for the best price-performance" (https://aws.amazon.com/blogs/machine-learning/prompting-for-the-best-price-performance/); the price table on https://aws.amazon.com/bedrock/pricing/ is rendered by JavaScript and I could not read the Nova rows, so check them there before relying on these.
- Not included: Lambda (requests and GB-seconds), API Gateway REST requests, CloudFront, S3, CloudWatch Logs and Secrets Manager (about USD 0.40 per month per secret, from the problem text). I did not look up those prices; they are per request or per GB, so at 20,000 calls they should be small next to the inference cost for Gemini, but I have not checked that.
- Observation: input cost is small at this volume; output tokens and conversation history dominate. With Gemini, output costs about 10 times Nova Lite's.

### Implementation

Not run (no deployment). Planned change for when I can deploy: `model_id = "us.amazon.nova-micro-v1:0"`.

- Change and reason — Nova Micro is cheaper (estimate above) and text-only, which is enough for this chat app.
- Plan differences (final line and changed resources) — expected `Plan: 0 to add, 1 to change, 0 to destroy.` (`aws_lambda_function.chat`, environment `MODEL_ID` in place); stop if the bucket or distribution would be replaced.
- Before/after results for the same question — not run.
- Rollback procedure and result — restore `model_id = "us.amazon.nova-lite-v1:0"` in `terraform.tfvars`, plan (expect 0/1/0) and apply. Not run.

### Advanced 1

- Provider and model — Google Gemini API, `gemini-3.5-flash-lite` (available; no fallback needed).
- API details (authentication and request/response format)
  - Bedrock: `invoke_model` signed with the Lambda's IAM role; request `messages[].content[].text` and `inferenceConfig.maxTokens`; response `output.message.content[0].text`, `stopReason`, `usage.inputTokens / outputTokens`.
  - Gemini: HTTPS `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` with the header `x-goog-api-key` (no IAM); request `contents[].parts[].text` with roles `user` / `model` and `generationConfig.maxOutputTokens`; response `candidates[0].content.parts[].text`, `candidates[0].finishReason`, `usageMetadata.promptTokenCount / candidatesTokenCount`.
  - Conversion in `index.py`: `assistant` → `model`, `content` → `parts`, `maxTokens` → `maxOutputTokens`, only in the request sent to Gemini. The response to the frontend keeps the same `{success, response, conversationHistory}` with `user` / `assistant` roles (checked in test b: history roles came back as `user, assistant, user, assistant`).
  - Implementation: Python standard library `urllib.request` only, so no extra package has to be zipped with the Lambda. 25-second timeout, below API Gateway's 29-second limit. Each call logs one `LLM result:` line with provider, model, finish reason, token counts and latency, for both providers.
- How the API key was provided (omit the key)
  - Real deployment: `aws secretsmanager create-secret --name simplechat/gemini-api-key --secret-string "$GEMINI_API_KEY"`. Terraform reads only the secret's metadata (`data "aws_secretsmanager_secret" "gemini"`), grants `secretsmanager:GetSecretValue` on that one ARN (`aws_iam_role_policy.chat_lambda_gemini_secret`), and passes the ARN as `GEMINI_SECRET_ARN`. `index.py` reads the secret once per Lambda instance and caches it. The key is never in code, Git, the plan or the state.
  - Local run: a fake Secrets Manager returned the key from my `.env`, which Git ignores. The harness checked that the handler asked for exactly the configured secret ARN, and recorded one read per loaded handler instance (2 instances, 2 reads, so the cache worked within an instance).
- Results (real local runs on 2026-12-06, `python simplechat/local/run_advanced1.py`)

| Test | HTTP | Latency | finishReason | Tokens in / out | Result |
|---|---|---|---|---|---|
| a. "Tell me the story of Momotaro in three lines." | 200 | 1,166 ms | STOP | 13 / 73 | Three-line story (peach boy, journey to defeat the ogres, dog / monkey / pheasant) |
| b. Follow-up with 2-turn history: "Who were Momotaro's three animal companions? Answer in one line." | 200 | 780 ms | STOP | 104 / 20 | "Momotaro's three animal companions were a talking dog, a monkey, and a pheasant." The answer uses the history |
| c1. Body is not JSON | 400 | 0 ms | — | — | `request body must be JSON` |
| c2. Missing `message` | 400 | 0 ms | — | — | `message must be a non-empty string` |
| c3. History role `system` | 400 | 0 ms | — | — | `conversationHistory has an invalid message`; no Gemini or AWS call was made during c1-c3 |
| d. Unknown model name | 500 | 367 ms | — | — | Gemini returned HTTP 404; the handler logged `Error: Gemini HTTP 404: ...` and returned the generic `Internal server error` |
| e. Bedrock path, **fake** Nova response | 200 | 0 ms | end_turn | 10 / 4 (fake) | Confirms the default Bedrock path still parses; not a real Bedrock call |

  Log lines from test a:
  ```text
  Using model: gemini-3.5-flash-lite via gemini
  LLM result: {"stop_reason": "STOP", "input_tokens": 13, "output_tokens": 73, "thinking_tokens": null, "provider": "gemini", "model": "gemini-3.5-flash-lite", "max_output_tokens": 512, "latency_ms": 1166}
  ```
- Observed failure and evidence for its cause and fix — In test d the Gemini error body is multi-line JSON, and the first version of the handler logged it as several lines, which CloudWatch would split into separate log events (only `Error: Gemini HTTP 404: {` was in the first line). Fix: the handler now collapses the error body to one line before logging. I did not see a 429 or a timeout in these runs.
- Restoration before Advanced 2 (final plan line and `Using model:`) — not run. Because the provider is a variable, restoring Bedrock does not need a code revert: set `llm_provider = "bedrock"` and `model_id = "us.amazon.nova-lite-v1:0"` in `terraform.tfvars`, plan (expected `Plan: 0 to add, 1 to change, 1 to destroy.`: the Lambda environment changes and `aws_iam_role_policy.chat_lambda_gemini_secret[0]` is destroyed), apply, and check `Using model: us.amazon.nova-lite-v1:0 via bedrock` in the logs. Delete the secret at final cleanup.
- Expected plan when switching to Gemini — `Plan: 1 to add, 1 to change, 0 to destroy.` (`aws_iam_role_policy.chat_lambda_gemini_secret[0]` added; `aws_lambda_function.chat` environment `LLM_PROVIDER`, `MODEL_ID`, `GEMINI_SECRET_ARN` updated in place). A precondition stops the plan if `llm_provider` and `model_id` do not match (for example a Nova ID with the Gemini provider).

### Advanced 2

<!-- Redact IDs and emails. Use the redacted STEP 3 command for plan excerpts. -->

Versions 1 (Blue) and 2 (Green) ran as two copies of the handler with different settings, both calling the real Gemini API, with a weighted random choice per request standing in for the alias routing. Blue is the Advanced 1 configuration (`gemini-3.5-flash-lite`, `max_output_tokens = 512`); on a real deployment Blue would be Nova Lite.

- 2-1 criteria set before Green
  - Zero errors (no exceptions, no non-200 responses).
  - Green's average latency ≤ 2 × Blue's average, and Green's maximum ≤ 2 × Blue's maximum, excluding each version's first (warm-up) call.
  - Relevant, complete answers: no `finishReason` of `MAX_TOKENS`, and the answers read as complete.
  - Minimum sample: if 30 canary calls give fewer than 3 Green samples, run more batches of 30 until there are at least 3 before deciding.
- 2-1 Green change — `max_output_tokens = 16` (the 2-2 truncation scenario), set as a Terraform variable so the change publishes a new Lambda version without editing code.
- 2-1 final plan lines for alias, canary, switch and rollback (expected, not run)
  - Enable the alias (`enable_blue_green = true`): `Plan: 3 to add, 3 to change, 2 to destroy.` (add `aws_lambda_alias.live[0]`, the new qualified `aws_lambda_permission.api_gateway` and a new `aws_api_gateway_deployment.chatbot`; change the function (`publish`), `aws_api_gateway_integration.chat_post` (`uri` to the alias) and `aws_api_gateway_stage.prod`; destroy the old permission and deployment).
  - Canary (`max_output_tokens = 16`, `stable_version = "1"`, `canary_weight = 0.1`): `Plan: 0 to add, 2 to change, 0 to destroy.` (the function publishes version 2; the alias gets `routing_config`).
  - Switch (`stable_version = "2"`, `canary_weight = 0`): `Plan: 0 to add, 1 to change, 0 to destroy.` (alias only).
  - Rollback (`stable_version = "1"`): `Plan: 0 to add, 1 to change, 0 to destroy.` (alias only). Version 1 keeps 512 tokens even though the variable now says 16, because published versions are immutable. The next code or configuration change would publish version 3 with 16, so restore `max_output_tokens` before changing anything else.
- 2-1 canary counts by version and observed differences — alias routing `function_version = 1`, `additional_version_weights = {2: 0.1}`; 30 real Gemini calls on 2026-12-06, 4 s apart, one batch (3 Green samples, so the minimum was met). `python simplechat/local/run_canary.py canary --stable 1 --latest 2 --weight 0.1`

| Version | Calls | HTTP 200 | Errors | Avg ms (warm) | Max ms (warm) | finishReason | Truncated |
|---|---|---|---|---|---|---|---|
| 1 (Blue, 512 tokens) | 27 | 27 | 0 | 2,278 | 16,091 | STOP × 27 | 0 |
| 2 (Green, 16 tokens) | 3 | 2 | 1 | 1,138 | 1,259 | MAX_TOKENS × 2, none × 1 | 2 |

  - Green's two HTTP 200 answers were both cut mid-sentence: "An elderly couple finds a magical baby boy born inside a giant" (12 output tokens, `MAX_TOKENS`). A dashboard counting only status codes would show 2 of 3 successes and no sign of the truncation.
  - Green's first call (call 7) failed: `Error: Gemini request failed: The read operation timed out` after 26 s (the handler's 25 s limit), HTTP 500. It was also Green's warm-up call, so the latency check excluded it; the error check still caught it. I do not think the 16-token limit caused the timeout: Blue had two slow calls of about 16 s in the same run (calls 19 and 25), which points to slow responses from the API at that time. With one sample I cannot confirm the cause.
  - Blue's average (2,278 ms) is pulled up by those two 16 s calls; its other 24 warm calls took 862 to 1,560 ms. Green's latency is below Blue's because it generates 12 tokens instead of about 90.
  - Checks: zero errors ✗, average latency ≤ 2 × Blue ✓, maximum latency ≤ 2 × Blue ✓, no truncation ✗. Recommendation from the script: roll back to Blue.
- 2-1 switch or rollback decision and reason — **Rolled back to Blue.** Green failed "zero errors" and "no truncation". The truncation alone decides it: every successful Green answer stopped mid-sentence. Alias routing after rollback: `function_version = 1`, no `additional_version_weights`. Real-run equivalent: `canary_weight = 0`, `stable_version = "1"` and `max_output_tokens = 512` in the same edit (so the next publish does not create a 16-token version 3), expected `Plan: 0 to add, 1 to change, 0 to destroy.` with only `aws_lambda_alias.live[0]` changing. Verification: 5 real calls after the rollback, all on version 1, HTTP 200, `STOP`, 980 to 1,297 ms (`run_canary.py rollback --to 1 --calls 5`).
- 2-1 rollback time — 1.09 s from changing the alias routing to the first complete answer from version 1, measured locally. A real rollback adds `terraform plan` and `apply` (an alias update, no new version), which I could not measure here. I did not run the optional healthy-Green switch.
- 2-1 drift after changing the alias outside Terraform and how you reconciled it — not possible without AWS. Expected: after `aws lambda update-alias ... --function-version 2`, `terraform plan` shows `aws_lambda_alias.live[0]` with `function_version` changing back to the value in `terraform.tfvars`. Either apply to restore the code's value, or set `stable_version` to the emergency value so code and deployment agree.
- 2-2 AI used and prompt — Kiro (AI coding assistant), with automatic approval off and the three approval checkpoints I set from section 2-2: before the Green canary, after measuring it, and before the switch or rollback. My prompt (abridged): "Simulate a 90/10 split (30+ calls) using two real handler configurations, Green with `maxOutputTokens = 16`; stop and report to me before running the Green canary, after measuring it with a table of version counts, errors, latencies and finish reasons with your recommendation, and before the final switch or rollback; wait for my approval at each checkpoint."
- 2-2 deployment report and decision — Checkpoint 1, before the canary. The AI reported: Blue = `gemini-3.5-flash-lite` with 512 tokens, Green = the same with only `max_output_tokens = 16`; alias `stable_version = "1"`, `canary_weight = 0.1`; real-run equivalent `0 to add, 2 to change, 0 to destroy` with no replacements or deletions; 30 real calls 4 s apart with a fixed seed (an offline dry run with the same seed sent 3 calls to Green, meeting the minimum); the four criteria; and its expectation that Green would return HTTP 200 with `MAX_TOKENS`. **Decision: I approved the canary.**
- 2-2 canary report and decision — Checkpoint 2, after measuring. The AI reported the table above, the four checks (2 failed), the truncated answer text, and that the Green timeout was probably unrelated to the change but unconfirmed with one sample. It also pointed out that the latency checks passed partly because the failed call was Green's excluded warm-up call, and that Green is faster only because it writes 12 tokens. Recommendation: roll back to Blue. **Decision: I accepted the rollback.**
- 2-2 switch report and decision — Checkpoint 3, before executing. The AI showed the alias before and after (`{2: 0.1}` → no weights, 100 % to version 1), the real-run plan to expect (alias only, `0/1/0`), the two things to check before a real apply (only the alias changes; reset `max_output_tokens` to 512 in the same edit), and the 5-call verification. **Decision: I approved; the rollback ran and verified as above.**
- 2-2 AI mistakes or rule violations and differences from 2-1
  - The AI stopped and waited at all three checkpoints and did not call AWS, apply anything or use automatic approval.
  - Mistakes: it first wrote the wrong date (2026-12-07) into this file without checking, and corrected it to 2026-12-06 after checking the system date. Its first Gemini error logging split one error over several lines (found in test d and fixed). Its canary run wrote no progress to the log file while running because output was buffered, so progress could only be checked from the result file.
  - Deviation it disclosed: the 2-1 alias resources are behind `enable_blue_green` instead of always on, to keep the exercise baseline at 36 resources.
  - Differences from 2-1: I did not do a separate 2-1 run by hand; the assistant ran the stages and checks, and I decided at each checkpoint after reviewing its reports and the raw results in `simplechat/local/out/`. No AWS permissions were involved this time, so the main risk of 2-2, an agent holding real AWS permissions, is still to be tested on a real deployment.

## Cleanup

<!-- Complete and push when done with AWS. If continuing beyond the deadline, record the planned cleanup date and update this section afterward. -->

- Cleanup status (done / scheduled, with date) — Nothing to clean up: no AWS resources, state bucket or secret were created from this laptop. When I deploy for real, I will follow the cleanup section and delete the `simplechat/gemini-api-key` secret.
- Final `terraform destroy` line — not applicable
- Final state bucket deletion line (redact the account ID) — not applicable
