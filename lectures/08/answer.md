# Lecture 08 answers

## Exercise

<!-- Leave incomplete steps blank. -->

- STEP 1–3 decisions (pass / fail): STEP 1 passed (`reference`, exit 0). STEP 2 failed (`no-citations`, exit 1): all 3 cases failed the citation and expected-lecture checks. STEP 3 passed again (`restored`, exit 0). Model `gemini-3.5-flash-lite`, one run each, 2026-12-11.

| Run | Gate | pass_rate | citation_rate | expected_lecture_rate | search_error_rate | instructions_sha | requests / question | Latency mean / median / max (s) | Tokens in / out |
|---|---|---|---|---|---|---|---|---|---|
| reference (STEP 1) | pass | 1.00 | 1.00 | 1.00 | 0.00 | `28311a20723b` | 2.33 | 7.1 / 6.5 / 9.3 | 9,958 / 711 |
| no-citations (STEP 2) | **fail** | 0.00 | 0.00 | 0.00 | 0.00 | `189ff346c6ad` | 2.33 | 5.8 / 5.5 / 8.0 | 9,526 / 596 |
| restored (STEP 3) | pass | 1.00 | 1.00 | 1.00 | 0.00 | `28311a20723b` | 2.00 | 4.6 / 4.7 / 5.5 | 6,875 / 508 |

- Why STEP 2 failed, based on the runs and traces:
  - Only `instructions_sha` changed between the runs (`28311a20723b` → `189ff346c6ad`). Model, `tools_sha`, `index_sha`, `rag_top_k` and the evaluation set were identical, and the `no-citations` run was marked `git_dirty = True`. So the one deleted line is the only cause.
  - Retrieval still worked: `search_error_rate` was 0.00 and the `search_materials` spans in the trace returned the right pages (for the loop question, Lecture 3 p.12, "Loop: tool results are fed back to the model automatically"). The failure is in answer generation, not in search.
  - Without the instruction the model still mentioned sources, but not in a format the gate recognizes. For example the LoRA answer began "According to Lecture 2 (specifically pages 51 and 52)", which has no `Lecture N · PDF p.N` citation, so both the citation and the expected-lecture rules failed.
  - `pytest` passed (30 tests) with the line removed, both on its own and as stage 0 of the gate, because the tests use a deterministic test model. Only stage 1, with the live model, caught the regression.
- Notes or questions:
  - Every run reported "Changed since baseline: Evaluation set", although the evaluation set did not change. On Windows, Git (`core.autocrlf=true`) checks out `data/eval/lec08_regression.jsonl` with CRLF line endings, and the gate hashes the raw bytes. The same file hashes to `3c1237c00768` with CRLF and `842df824d9ab` with LF, and the LF value is exactly the baseline. A fingerprint over raw bytes depends on the operating system. Normalizing line endings before hashing, or a `.gitattributes` rule with `eol=lf` for `data/eval/*`, would fix it. Question: should the course gate normalize line endings?
  - The `restored` run was cheaper and faster than `reference` (2.00 vs 2.33 requests per question, 6,875 vs 9,958 input tokens) with the same configuration, because the model searched once for the loop question instead of twice. One run per configuration is not enough to compare latency or cost.
  - I ran this in a local Python environment instead of Codespaces, with MLflow 3.18.0 installed with pip.

## Homework

<!-- Complete one level. -->

- Level (Basic / Implementation / Advanced):
- What you did:
- Results:
- Notes or questions:
