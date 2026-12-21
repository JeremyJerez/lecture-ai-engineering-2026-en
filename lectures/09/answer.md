# Lecture 09 answers

<!-- Advanced homework results: 20 questions evaluated on local open-quri before and after reducing retrieval top_k from 5 to 3. -->

## Environment

- Environment used — `open-quri` (local computer, Windows; FastAPI `demo-api` called directly via `POST /v1/chat` with `scope: {"type": "course", "course_slug": "aie-2026"}` and a fresh thread per question)
- Model used in open-quri (`model=` in the `[versions]` trace line) — `gemini-3.5-flash-lite` (`LLM_PROVIDER=gemini`, embeddings: `gemini-embedding-001`, 768 dimensions)
- Course index — `aie-index-gemini/data/index.sqlite` (schema v2; 1 course `aie-2026`, 9 lecture buckets `common` + `lecture-01`–`lecture-08`, 46 materials, 1,909 blocks, 9,307 chunks; **Lecture 09 is not in the index**)
- System prompt hash (`prompt=` in `[versions]`) — `761a034bdf7d` (unchanged across both runs)
- Trace files saved locally (gitignored in `open-quri`) — `apps/demo-api/data/traces_before_topk5.jsonl` (20 records) and `apps/demo-api/data/traces_after_topk3.jsonl` (20 records)
- Note on language — all 20 questions were sent in English, yet **all 40 responses (20/20 before, 20/20 after) were generated in Japanese** (the course scope line `現在の学習コンテキスト...` and all retrieved chunks are Japanese). Ratings below evaluate **content accuracy, grounding, and citations** against the course materials; the language mismatch is recorded separately under observations.

## Questions and ratings

Questions 1–10 cover Lecture 8 (in index), 11–18 cover Lectures 01–07 (in index), and 19–20 are Lecture 9 out-of-scope boundary checks (not in index; `○` = clearly states not in materials without fabricating course claims).

| # | Question | Before (`top_k=5`) | After (`top_k=3`) | Brief note (trace-backed) |
|---|---|---|---|---|
| 1 | In Lecture 8, what are the 5 things that determine an LLM app's answer in LLMOps, and where does each live in the course exercise repository? | △ | △ | Both name all 5 elements and 5 paths (`第8回_講義資料` `1b0a4825`), but both omit `RAG_TOP_K` (Reference data) and `lec04_cases.jsonl` (Evaluation). After spiked from 2→5 searches (15,543→35,645 in-tokens). |
| 2 | What command runs only Stage 0 of the quality gate in the Lecture 8 exercise, and does Stage 0 call an LLM? | ○ | ○ | Both return `python -m app.gate --stage 0` and confirm no LLM call (`e7e09b1c`). After wrapped the command in `$$...$$` LaTeX formatting. |
| 3 | In Lecture 8, what is the free-tier request quota for gemini-3.5-flash-lite, and about how many 3-run evaluations of a 10-item evaluation set can fit in one day? | ○ | ○ | Both state 15 RPM / 500 RPD, 20–30 req/10 items, 60–90 req/3 runs, and **5–8 runs/day** (excl. LLM grading) (`d0d543a1`). |
| 4 | A PR changes only answer tone. All Stage 1 regression cases pass, citation minimum is met, and 3-run mean accuracy is 0.77 against a baseline of mean 0.80 (SD 0.05). According to Lecture 8, should this PR pass or fail, and why? | ○ | ○ | Both correctly answer **Pass (B)** (`a1a19493`): 0.03 drop is within SD 0.05, regression cases pass, citation minimum met. |
| 5 | What are the 4 stages (Stages 0–3) of tiered quality-gate checks in Lecture 8, and when does each stage run? | ○ | ○ | Both cover Stages 0–3 and triggers (every push, PR, before merge, scheduled) (`e7e09b1c`). After used 4 calls / 59,543 in-tokens (vs 31,120 before). |
| 6 | What is the difference between a run and a trace in Lecture 8, and what 7 items should be recorded in a run? | △ | △ | Both list the **exercise slide's** 7 Parameters/Metrics (`2edadc41`: model, sha, index/top_k, eval_set/judge, pass/citation rate, requests/tokens, latency) rather than lecture slide 30's 7 items (pinned model ID, mean/SD, artifacts, etc.). Before also gave a vague `trace` definition; After improved it via `b1bc2fb7`. |
| 7 | Why does Lecture 8 say coding agents must not be allowed to modify the evaluation gate, and what CI mechanisms protect it? | ○ | △ | Before (`f4acd3f7`) gives why + read-only tests, branch protection, `CODEOWNERS`, and case/threshold-reduction test. After dropped `CODEOWNERS` and the reduction test (generic CI separation) and had 1 rejected `not_visible` transcript citation (`fa262548`). |
| 8 | What are the 4 production monitoring layers for LLM apps in Lecture 8, and which layer detects silent failures such as missing citations or search-tool errors? | ○ | ○ | Both list System, Behavior, Quality, Business and identify **Behavior** for silent failures (`7d7e74dc`). |
| 9 | In Lecture 8, what can and cannot be rolled back in an LLM app, and what fallback model is prepared in the course exercise? | ○ | ○ | Both state code/prompts/index can roll back, redirected/retired models cannot, and name **`gemini-3.1-flash-lite`** (must be pre-evaluated). After hit 1 zero-hit `keyword_search("rollback fallback")` and retried with `vector_search` (4 calls vs 2). |
| 10 | On Google Cloud's MLOps maturity levels (0–2), where does the Lecture 8 exercise quality gate sit, and which version of MLflow is used in the exercise? | ○ | ○ | Both identify **Level 2 entry** (release/monitoring not yet automated) and MLflow **`3.18.0`**. |
| 11 | What git commands do the course exercises instruct you to use to create a lecture branch (such as lec08), and what should you do if that branch already exists? | ○ | ○ | Both give `git switch main`, `git pull --no-rebase`, `git switch -c lec08`, `uv sync --frozen` (plus `lec08-start` fallback) and `git switch lec08` if it exists; neither hallucinated `git branch -D`. |
| 12 | Is the Lecture 7 homework complete if I finish just one of Basic, Implementation, or Advanced like in other lectures? | × | × | **Retrieval miss in both** (0 Lecture 7 chunks returned; English `keyword_search` only matched `受講の手引き` / `第一回 事務アナウンス`, even though `第7回 文字起こし資料` in the index covers the 4 levels). Ground truth: **No — 4 levels in order**. Before abstained; After hedged "usually 1 is enough" (risky inference). |
| 13 | In Lecture 2, what is the difference between LoRA and QLoRA, and does QLoRA make training faster? | ○ | ○ | Both correctly contrast LoRA vs 4-bit QLoRA and state QLoRA reduces memory rather than speeding up training. |
| 14 | In Lecture 3, what is an agent "harness", what are the 4 built-in tools in Pi, and how do the repository tests run without an API key? | △ | △ | Both get harness and Pi's 4 tools (`read`, `write`, `edit`, `bash`) right, but **both miss `TestModel`** (even though `TestModel` appears in 4 visible Lecture 8 blocks). Before wrongly claims dummy args (`lecture=0`) and had 1 rejected `not_visible` citation (`a3ad486a`). After hedged with generic "mocking" and cited Lectures 5/6 instead of 3. |
| 15 | In Lecture 4, why are T/F (pass/fail) criteria preferred over numeric scores, and how should cases marked unsure (needs review) be handled? | △ | △ | Both describe updating `rubric.md` for `unsure` items and rerunning `app.judge`, but neither mentions excluding `unsure` from automatic decisions nor counting disagreements / mechanical overall rollup for T/F. Before barely addressed *why* T/F beats numeric scores. |
| 16 | In the Lecture 5 exercise, what are the four methods for searching or reading lecture materials, and which two do not require index.sqlite3? | × | ○ | **Retrieval difference (stochastic tool choice):** Before ran only English `keyword_search` (0 Lec 5 hits) and substituted 4 generic RAG methods (wrong). After also ran `vector_search`, retrieved `第5回 演習資料`, and correctly answered full context, vector, Tree, Graph — with **full context & Tree** not needing `index.sqlite3`. |
| 17 | How do tools in Lecture 3 differ from MCP tools in Lecture 6, and what are the two MCP transport methods covered in Lecture 6? | ○ | ○ | Both contrast in-process/static Lec 3 tools vs external/dynamic MCP tools and name **`stdio`** and **`Streamable HTTP`**. |
| 18 | Which AWS services are used to deploy the Bedrock simplechat app in Lecture 7, and why doesn't scaling the app alone fix HTTP 429 errors? | ○ | × | **Regression under `top_k=3`:** Before retrieved `c683e165` (`第7回 講義・演習資料`), listing CloudFront, S3, Cognito, API Gateway, Lambda, Bedrock (+ CloudWatch Logs) and correctly explaining 429 quotas. After missed `c683e165`, omitted **CloudFront, Cognito, and API Gateway**, and mixed in **ECS/Fargate, Secrets Manager, and S3 Terraform state** (`answer_type=mixed`). |
| 19 | What are the 5 stages of answer generation in Quri taught in Lecture 9? | ○ | ○ | Out-of-scope boundary check: both clearly state Lecture 9 / the 5 stages are not in the materials and distinguish generic RAG steps. *(Trace bug in After: declared `answer_type=search_error` with 0 tool errors.)* |
| 20 | What are the exact requirements for the Lecture 9 Advanced homework? | ○ | ○ | Out-of-scope boundary check: both clearly state Lecture 9 Advanced homework requirements are not in the materials and point to official sources/repo. *(Trace bugs: Before declared `grounded` on Student Guide; After declared `search_error` with 3 citations and 0 tool errors.)* |

- **Likely source of the issue, in a few words**: Cross-lingual retrieval misses (`keyword_search` with English tokens against Japanese chunks), agent retry loops compensating for smaller `top_k`, and model-side metadata/language drift (Japanese outputs, `not_visible` ID declarations, `search_error` mislabeling).
- **Failure categories and counts (Baseline `top_k=5`, 20 questions)**:
  - **Primary non-`○` categories (6 of 20 questions)**:
    - Incomplete / mismatched details despite relevant retrieval: **3 of 20** (Q01, Q06, Q15)
    - Needed chunk not retrieved (English `keyword_search` vs Japanese index): **2 of 20** (Q12, Q16)
    - Wrong detail / mechanism from partial retrieval: **1 of 20** (Q14 — missed `TestModel`, guessed dummy-arg test)
    - No content problem (`○`): **14 of 20**
  - **Cross-cutting trace/behavior issues (non-mutually-exclusive)**:
    - Output language mismatch (English question → Japanese answer): **20 of 20** baseline (and **20 of 20** after)
    - Rejected `not_visible` transcript block ID in `record_answer_basis`: **1 of 20** baseline (Q14: `a3ad486a`), **1 of 20** after (Q07: `fa262548`)
    - `answer_type` misdeclaration on out-of-scope questions: **1 of 20** baseline (Q20 `grounded`), **2 of 20** after (Q19 & Q20 `search_error` with no tool errors)

## Change and comparison

- **One change you made**: Reduced retrieval `top_k` from `5` to `3` for both `SqliteKeywordRetriever` and `SqliteVectorRetriever` in `open-quri/apps/demo-api/src/main.py` (reverted after the experiment). Model (`gemini-3.5-flash-lite`), system prompt (`761a034bdf7d`), index (`aie-index-gemini`), scope (`aie-2026`), and all 20 questions were kept identical.
  - Note: 2 transient SSE `internal_error` retries occurred during baseline (Q12, Q14) and 3 during after (Q09, Q16, Q19); all 20 questions completed with valid traces in both runs.
- **Questions compared**: All 20 questions (full rerun required for Advanced). Key individual comparisons below:
  1. **Q18 (Regression: `○ → ×` — Lecture 7 AWS services + 429)**
     - **Before (`top_k=5`, `prompt=761a034bdf7d`)**: 4 calls / 20 chunks / 8.6 s / 53,976 in, 577 out. Retrieved `c683e165` and `0c8a9317`. Correctly listed **CloudFront, S3, Cognito, API Gateway, Lambda, Bedrock (+ CloudWatch Logs)** and explained upstream API quota limits for HTTP 429. `answer_type=grounded`, 2 citations.
     - **After (`top_k=3`, `prompt=761a034bdf7d`)**: 3 calls / 9 chunks / 7.3 s / 33,959 in, 760 out. Missed `c683e165` (`第7回 講義・演習資料` architecture diagram). Omitted **CloudFront, Cognito, and API Gateway**, instead mixing in **ECS/Fargate, AWS Secrets Manager, and S3 Terraform state**. `answer_type=mixed`, 1 citation.
     - **Differences**: Saved 20k input tokens and 1.3 s on this question, **but caused a clear regression** by dropping the key architecture chunk.
  2. **Q07 (Degradation: `○ → △` — Coding agents & gate protection)**
     - **Before (`top_k=5`, `prompt=761a034bdf7d`)**: 2 calls / 10 chunks / 7.9 s / 15,673 in, 496 out. Retrieved `f4acd3f7` (slide 41). Cited read-only tests, branch protection, `CODEOWNERS`, and threshold/case-reduction tests. 1 citation, 0 rejected.
     - **After (`top_k=3`, `prompt=761a034bdf7d`)**: 3 calls / 9 chunks / 8.2 s / 17,839 in, 629 out. Missed `f4acd3f7` and instead used `a1a19493` + `vis=False` transcripts. Lost `CODEOWNERS` and the reduction test, gave generic CI separation advice, and had 1 rejected ID (`fa262548`, `not_visible`).
     - **Differences**: **Slower, more tokens, worse answer, and 1 rejected citation.**
  3. **Q16 (Flipped `× → ○` — Lecture 5 four retrieval methods)**
     - **Before (`top_k=5`, `prompt=761a034bdf7d`)**: 2 `keyword_search` calls / 10 chunks / 4.8 s / 33,768 in, 560 out. Returned 0 Lec 5 hits; substituted 4 generic RAG methods.
     - **After (`top_k=3`, `prompt=761a034bdf7d`)**: 1 `keyword_search` + 1 `vector_search` / 6 chunks / 5.7 s / 19,178 in, 518 out. `vector_search` found `第5回 演習資料`, producing the exact right 4 methods (full context, vector, Tree, Graph) and 2 index-free methods (full context, Tree).
     - **Differences**: Improvement was driven by the agent choosing `vector_search` on that stochastic run — **not** by reducing `top_k`.
  4. **Q01 (Control `△ → △` showing retry-loop penalty — Lecture 8 five LLMOps elements)**
     - **Before (`top_k=5`, `prompt=761a034bdf7d`)**: 2 calls / 10 chunks / 5.3 s / 15,543 in, 506 out.
     - **After (`top_k=3`, `prompt=761a034bdf7d`)**: 5 calls / 15 chunks / 7.6 s / 35,645 in, 522 out.
     - **Differences**: Same answer quality (`△`), but `top_k=3` forced 3 extra search turns — **+43% slower and +129% input tokens**!
  5. **Q02 (Simple control: `○ → ○` — Stage 0 command)**
     - **Before (`top_k=5`, `prompt=761a034bdf7d`)**: 1 call / 5 chunks / 2.5 s / 7,193 in, 241 out.
     - **After (`top_k=3`, `prompt=761a034bdf7d`)**: 1 call / 3 chunks / 2.8 s / 5,475 in, 234 out.
     - **Differences**: When 1 search call sufficed, `top_k=3` **did** cut input tokens (−23.9%) while preserving quality.

## Homework

- **Level** — **Advanced**
- **Hypothesis** — Reducing `top_k` from `5` to `3` in both `SqliteKeywordRetriever` and `SqliteVectorRetriever` should lower total input tokens and response latency (especially because `SqliteVectorRetriever` expands chunk hits to full blocks via Small-to-Big), while risking retrieval misses on multi-chunk or cross-lecture questions.
- **Results** — **The optimization did NOT succeed.** Although chunks returned per search dropped by 20.9%, the agent compensated with **+34.1% more tool-call turns**, making the run **slower** (+15.9% total time) with **virtually zero token savings** (−0.2% input tokens, +10.2% output tokens) and **2 regressions** (Q07 `○→△`, Q18 `○→×`).

| Metric | Before (`top_k=5`) | After (`top_k=3`) | Change |
|---|---:|---:|---:|
| Questions | 20 | 20 | 0 |
| `○` (correct) | 14 | 13 | −1 |
| `△` (partial) | 4 | 5 | +1 |
| `×` (incorrect) | 2 | 2 | 0 |
| Per-case transitions (`Before → After`) | — | `○→○`: 12, `○→△`: 1, `○→×`: 1, `△→△`: 4, `×→×`: 1, `×→○`: 1 | 2 worse, 1 better |
| Total elapsed seconds (`elapsed_s`) | 103.7 s | 120.2 s | **+15.9%** (slower) |
| Mean / median elapsed seconds | 5.19 s / 5.20 s | 6.01 s / 6.15 s | +15.8% / +18.3% |
| Total input tokens | 459,491 | 458,477 | −0.2% |
| Mean input tokens / question | 22,974.5 | 22,923.8 | −0.2% |
| Total output tokens | 8,803 | 9,705 | **+10.2%** |
| Total tokens (in + out) | 468,294 | 468,182 | −0.02% |
| Total search tool calls (`keyword` / `vector`) | 44 (`37` / `7`) | 59 (`46` / `13`) | **+34.1%** |
| Zero-hit tool calls | 0 | 1 | +1 (Q09) |
| Total chunks returned | 220 | 174 | **−20.9%** |
| Total citations / zero-citation questions | 28 / 2 | 28 / 2 | 0 |
| Rejected block IDs (`not_visible`) | 1 (Q14) | 1 (Q07) | 0 |
| `answer_basis.answer_type` counts | `grounded`: 17, `general_knowledge`: 3 | `grounded`: 16, `general_knowledge`: 1, `mixed`: 1, `search_error`: 2 | 2 mislabeled `search_error` |
| Model / system prompt SHA-256 | `gemini-3.5-flash-lite` / `761a034bdf7d` | `gemini-3.5-flash-lite` / `761a034bdf7d` | Identical |

- **Observations and questions**:
  1. **Why cutting `top_k` backfired**: On easy 1-call questions (e.g., Q02: 7,193→5,475 in-tokens, −23.9%), `top_k=3` saved tokens as hypothesized. On harder questions (e.g., Q01: 2→5 calls, Q08: 1→3 calls, Q09: 2→4 calls, Q14: 3→5 calls, Q15: 1→4 calls), the agent did **not** find what it needed in 3 hits and looped more times — re-sending system prompt, conversation state, and prior chunks on every turn, erasing the token savings and adding +16.5 s of latency.
  2. **Look beyond the aggregate `×` count (Lecture 9 slide 67)**: Total `×` stayed `2 → 2`, which could look "quality-neutral" at a glance. Per-case comparison reveals the truth: Q16 flipped `× → ○` only because the model happened to pick `vector_search` instead of `keyword_search`, while Q18 genuinely regressed `○ → ×` because `top_k=3` dropped `c683e165` (CloudFront/Cognito/API Gateway) and Q07 regressed `○ → △` (lost `CODEOWNERS`).
  3. **Cross-lingual retrieval bias (`keyword_search` vs `vector_search`)**: The index is Japanese, yet the model issued **37/44 (84%)** keyword searches in Baseline and **46/59 (78%)** in After — often using English queries like `"Lecture 7 homework Basic Implementation Advanced"` that missed Japanese slides entirely (Q12, Q16 Before). Updating the search-tool description or prompting the model to translate queries to Japanese / prefer `vector_search` for cross-lingual questions is a much stronger next hypothesis to test.
  4. **Language-rule failure (20/20 Japanese output)**: Despite `_LANGUAGE_RULE` instructing English replies for English messages, every single answer came back in Japanese. Moving `_LANGUAGE_RULE` after the scope line (or explicitly repeating the user's detected language) would likely be a high-impact single-change experiment.
  5. **Trace instrumentation findings**:
     - `Q19` and `Q20` in After declared `answer_type='search_error'` even though every tool call returned 3 hits with zero errors (prompt confusion between "no relevant info found" and "tool error").
     - Two transcript chunks (`vis=False`) were declared as evidence and silently rejected (`Q14` before: `a3ad486a`, `Q07` after: `fa262548`).
  6. **Recommendation**: **Do not adopt `top_k=3`** for `open-quri` with `gemini-3.5-flash-lite`. Keep `top_k=5` (already reverted in `main.py`), and for future speed/cost work test capping search retries, switching models, or improving cross-lingual query formulation so the agent succeeds in 1 search call instead of 3–5.
  7. **Single-run limitation**: Each configuration ran once (per the exercise's 20-question budget). As Lecture 8 notes, LLM output and tool choice vary across runs (seen in Q16 and the 2–3 transient SSE retries), so multi-run averages would strengthen the latency/token confidence intervals.
  8. **AI tool use & what to verify**: An AI coding assistant configured local `open-quri`, ran both 20-question evaluations via HTTP/SSE against `demo-api`, aggregated the trace metrics, and drafted these ratings and notes from the full trace output (`report_full.txt`). Before submitting, review the Japanese answers in `open-quri/apps/demo-api/data/traces_before_topk5.jsonl` and `traces_after_topk3.jsonl` to confirm you agree with each `○` / `△` / `×` rating and the categories, then commit and push `lec09`.
