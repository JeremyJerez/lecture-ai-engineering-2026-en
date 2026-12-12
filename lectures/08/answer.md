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

- Level (Basic / Implementation / Advanced): Advanced (quality gate in GitHub Actions)
- What you did:
  1. Copied `lectures/08/gate.yml` unchanged to `.github/workflows/gate.yml` on `lec08` and pushed it. Actions was already enabled on my fork.
  2. Added the repository secret `GEMINI_API_KEY` under Settings → Secrets and variables → Actions (separate from my local `.env`).
  3. Created `lec08-gate-test`, removed the same citation line from `INSTRUCTIONS` in `app/agent.py` as in STEP 2, committed "Remove citation instruction to test the gate", pushed, and opened trial PR #8 from `lec08-gate-test` into `lec08` in my own fork.
  4. Read the failing check, then ran `git revert --no-edit HEAD`, pushed, and checked that the job passed. Closed PR #8 without merging.
- Results (2026-12-12, runner `ubuntu-latest`):

| Run | Commit | Stage 0 | Stage 1 | pass_rate | citation_rate | Changed since baseline | Check |
|---|---|---|---|---|---|---|---|
| Line removed | `e6720a1` | passed | 3 cases failed (citation ✗, expected lecture ✗, search ✓) | 0.00 | 0.00 | Instructions | **failure** (exit code 1) |
| After revert | `8babe81` | passed | 3 cases passed | 1.00 | 1.00 | none | **success** |

  - The failure was in stage 1 only. Stage 0 (unit tests) passed with the line removed, so without the live-model stage the PR would have shown a green check.
  - The failing log had the same pattern as my local STEP 2: search worked, but the answers named sources without a `Lecture N · PDF p.N` citation, for example "According to Lecture 02: …" and "According to Lecture 03 (specifically in Part 2, "Building an agent"), …".
  - Recovery took one revert commit; the rerun started automatically on push and passed.
- Notes or questions:
  - **Line endings confirmed.** Locally on Windows every run reported "Changed since baseline: Evaluation set". In Actions on Linux the passing run reported "Changed since baseline: none". That confirms the cause I found in the exercise: Git checks the file out with CRLF on Windows (`core.autocrlf=true`), and the gate hashes the raw bytes. A `.gitattributes` rule such as `data/eval/* text eol=lf`, or normalizing line endings in `sha()`, would make the fingerprint the same on every machine.
  - **Protecting the gate.** The check itself does not stop a merge: anyone who can push could merge PR #8 with a red check, or edit `.github/workflows/gate.yml`, `app/gate.py` or `data/eval/*` to make the gate pass. To close those gaps:
    - Branch protection (or a ruleset) on `main` and `lec08` that requires the "Quality gate" check to pass and requires a pull request review before merging.
    - A `CODEOWNERS` file that assigns `.github/workflows/`, `app/gate.py` and `data/eval/` to a reviewer, together with "Require review from Code Owners", so a change to the gate or the evaluation data cannot be merged by the same person who wrote it.
    - Keep `permissions: contents: read` (already in the template) so the workflow cannot push changes itself.
  - **Secrets and forks.** The secret reached the trial PR because it came from a branch in my own repository. A PR from someone else's fork would not receive it, so stage 1 would be skipped with the warning step, and the check would pass after stage 0 only. A required check therefore should not count a run where stage 1 was skipped as a real pass.
  - Both CI runs printed "(uncommitted changes)" in `[config]`, even though the checkout was clean. I did not find which file the runner sees as modified; possibly something created during `uv sync`. Question: is that expected on the runner?
  - The template installs `uv` with `pipx install uv` without a version, and `actions/checkout@v6` is a moving tag. Pinning both (a `uv` version and the action's commit SHA) would make the gate itself reproducible.
  - AI tool use: I used an AI coding assistant (Kiro) to create the branches, commits and PR from my instructions, and to read the Actions logs; I added the Actions secret myself and decided each step. I checked the results above in the run logs.
