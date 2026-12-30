# Reflection Brief — Harness Engineering Capstone

**Name:** Akshay Naikwade
**Date:** 2026-12-30

Replace each `→` with your answer. Every answer cites at least one artifact from your own runs.

**Environment**

- Model(s): `claude-haiku-5-5` for live Systems 1 and 2; System 4 used a recorded response.
- OS / Python: Udacity Linux / Python 3.13.18 for Systems 1 and 2; Windows / Python 3.14.4 for Systems 3 and 4.
- Approx. API spend: $0.0492 based on a reported $30.00 starting balance and $29.9508 remaining; System 1 estimated $0.0205.

---

## Part 1 — Per-system

### System 1 — Agentic loop

1. **Loop control.** Quote the `stop_reason` sequence from one trace. Name the file and function that decides continue-vs-stop, and how.
   → My water-damage trace in `system1-claims-intake/live-run/claim_03_water_damage.jsonl` is `tool_use, tool_use, tool_use, tool_use, tool_use, end_turn`. `claims_intake/loop.py`'s `run()` continues on `tool_use`, returns on `end_turn`, and raises `UnexpectedStopReason` for other stop reasons.

2. **Anti-pattern.** Name one anti-pattern `test_antipatterns.py` checks for. What would break in your run if the loop used it?
   → `test_antipatterns.py` rejects a literal string-membership test against assistant text as loop control. If the loop tested output text instead of `stop_reason`, a natural-language phrase could accidentally keep or stop processing and routing would become nondeterministic. The passing suite is recorded in `system1-claims-intake/live-run/pytest.txt`.

3. **Tool design.** Pick two tools with overlapping inputs. How do the descriptions prevent misrouting? What did a structured tool error let the agent do that a generic string would not?
   → `lookup_policy` requires `policy_id`, while `record_claim_fact` requires `field` and `value`; `claims_intake/tools.py` describes lookup versus durable claim facts. The live water-damage trace shows both tools being used. Structured `_err` JSON provides an error category, retryability, and message for the model to interpret; I did not observe a structured-error recovery in this trace.

4. **Your numbers.** Quote the turn count and cost for one claim. How does it differ from the README sample, and why?
   → `system1-claims-intake/live-run/summary.md` reports the kitchen-fire claim as 4 turns, 18,344 input tokens, 1,341 output tokens, and an estimated $0.0025. The run used `claude-haiku-5-5`; turn counts and costs may differ from samples because tool calls and token usage vary by run.

### System 2 — Context strategy

5. **The reduction.** From `budget.json`: baseline tokens, assembled tokens, reduction %. Which section dominates the assembled context, and why keep it verbatim?
   → `system2-retail-context/live-run/budget.json` records 52,347 baseline tokens, 22,776 assembled tokens, and 56.49% reduction. The active section dominates at 21,374 tokens. It is kept verbatim because it is the current unresolved issue and may contain exact failure codes, card digits, and the customer's latest instructions.

6. **Summarize vs preserve.** State the rule for what gets summarized vs kept byte-exact, citing your per-section token numbers.
   → My `system2-retail-context/live-run/budget.json` reports 610 tokens for the resolved refund block, 543 for the resolved subscription block, and 21,374 for the active block. `retail_context/compressor.py` summarizes resolved segments while preserving the active segment verbatim.

7. **Facts block.** Compare `eval.jsonl` to `eval_control.jsonl`. Which question regressed, and what does that prove?
   → My `system2-retail-context/live-run/eval.jsonl` passes 5 of 6 questions; Q5's answer is incomplete. In `system2-retail-context/live-run/eval_control.jsonl`, Q1 and Q6 both fail with empty answers after the facts block is removed. Both responses used 256 output tokens, so these results show a regression but do not establish that removing the facts block alone caused it.

### System 3 — Claude Code config

8. **Path-scoped rules.** Quote the glob frontmatter from one rule file. Why is it better than a directory-level CLAUDE.md for cross-cutting conventions?
   → `system3-claude-config/.claude/rules/api.md` declares `paths: ["src/api/**/*"]`. This activates API conventions only for matching files, while cross-cutting test and React patterns can be scoped independently. It avoids duplicating directory-local instruction files and prevents unrelated modules from inheriting irrelevant rules.

9. **Forked skill.** Quote the `context: fork` and `allowed-tools` lines. What does running forked + read-only buy you? What breaks without it?
   → `system3-claude-config/.claude/skills/deploy-check/SKILL.md` contains `context: fork` and a read-only `allowed-tools` list including `Read`, `Grep`, `Glob`, `Bash(git status:*)`, and `Bash(git diff:*)`. This keeps verbose discovery out of the parent and limits the skill to the allowed tools. Without forking, intermediate output can clutter the main session; without the read-only allowlist, the check could have a wider mutation capability.

10. **Scope.** From the validator output: project-level vs user-level scope. Give one example of each from this config.
    → `system3-claude-config/CLAUDE.md` identifies project-level `./CLAUDE.md`, `.claude/rules/`, and standards as team-shared repository configuration. It identifies `~/.claude/CLAUDE.md` and personal commands or skills as user-level and unversioned. The API rule is project-level; a preferred personal `/morning` summary is the documented user-level example.

### System 4 — Orchestration

11. **Push work down.** Defects the SQL query returned vs warm-tier total. Name the indexed query. Why does the model never see the full history?
    → `system4-shift-monitoring/shift.txt` reports 17 new defects, while `system4-shift-monitoring/warm-query.txt` records 40 rows in the warm tier. `WarmStore.defects_since()` in `warm.py` performs `SELECT * FROM defects WHERE ts > ? ORDER BY ts DESC LIMIT ?` using the timestamp index. The invocation receives only that bounded result, not the full defect history.

12. **Crash recovery.** The resume-vs-fresh decision and its staleness threshold (`recovery.py`). Why is a fresh start with an injected summary sometimes more reliable than resuming?
    → `shift_monitor/recovery.py` starts fresh for an empty manifest or completion and resumes only incomplete work at 30 minutes or less; older work starts fresh with findings injected. A fresh run can avoid stale partial state while retaining the durable manifest summary. For fork isolation, `shift_monitor/fork.py` copies base hot state into `data/forks/<hypothesis_id>/` and uses fork-specific scratchpads; merging explicitly appends findings to the main scratchpad. `system4-shift-monitoring/pytest.txt` records passing recovery and fork tests.

13. **Small state.** Byte size of your `hot_state.json`. Why does the budget matter for a system run once per shift, indefinitely?
    → `system4-shift-monitoring/hot-state-bytes.txt` records 980 bytes, and `hot_state.json` contains only recent hashes, the shift summary, active alerts, and threshold statuses. A small bounded state prevents context growth from accumulating indefinitely across repeated 8-hour shifts.

---

## Part 2 — Synthesis

14. **Three layers.** Point to a file/artifact for each layer and justify.
    → Model: `claims_intake/system_prompt.py` supplies classification and escalation guidance to the model. Harness: `claims_intake/loop.py` enforces the stop_reason state machine and budget, as seen in `system1-claims-intake/live-run/claim_03_water_damage.jsonl`. Orchestration: `shift_monitor/pipeline.py` coordinates SQL filtering, invocation, and persistence across a shift; see `system4-shift-monitoring/shift.txt`.

15. **Deterministic vs prompt.** Cite one behavior guaranteed in code and one guided by prompt. When is each right?
    → `claims_intake/tools.py` guards against multiple terminal actions, while `claims_intake/system_prompt.py` guides classification and severity judgment. Deterministic code is right for safety boundaries and state transitions; prompts are right for interpretation and prose summaries. My `system1-claims-intake/live-run/claim_03_water_damage.jsonl` shows a classification and a single routing action.

16. **Context, two faces.** Compare context management in System 2 (intra-session) and System 4 (cross-session) with cited numbers from both. Same principle, different mechanism — how?
    → My `system2-retail-context/live-run/budget.json` shows a reduction from 52,347 to 22,776 tokens inside one session. `system4-shift-monitoring/hot-state-bytes.txt` records a 980-byte hot state, with the warm tier kept separately. Both maintain decision-relevant state, but System 2 assembles an intra-session prompt while System 4 persists bounded cross-shift state.

17. **Reliability you can't see in one run.** Name one behavior a test guarantees that a single successful run would not reveal. Why does it matter before shipping?
    → Claims tests check that double-terminal calls are rejected and that stop_reason, rather than text, controls the loop. My `system1-claims-intake/live-run/pytest.txt` records the suite passing. A one-off routed claim would not reveal that guard; it matters because repeated model tool calls must not corrupt queues.

18. **Blast radius.** Pick one system. What's the blast radius if it misbehaves, and what's the kill switch? Ground it in that system's tools, enforcement points, and state.
    → In the Claims system, a bad route affects an adjuster queue and potentially delays or misdirects a claim. The kill switches are policy validation, terminal-tool guards, the deterministic end-turn escalation backstop, and the input/wall-clock `Budget`. Evidence is in `claims_intake/tools.py`, `claims_intake/run.py`, and `system1-claims-intake/`.

---

## Part 3 — Honest assessment

19. **What broke.** One thing that failed first try in your environment, and how you fixed it. (If nothing, what you checked to be sure.)
    → My first pytest attempt failed because the project name in `pyproject.toml` had invalid TOML syntax. I corrected the name to `"claims_intake"` and ran the suite again. `system1-claims-intake/live-run/pytest.txt` records the resulting 30 passing tests.

20. **What you'd change.** One architectural decision you'd make differently, grounded in what you observed.
    → I would make the evaluation output budget configurable and record whether a response reaches its limit. In `system2-retail-context/live-run/eval.jsonl`, Q5's answer is incomplete and reports 256 output tokens; both control responses in `eval_control.jsonl` are empty and also report 256. Detecting possible truncation and retrying within a budget would help distinguish an output-limit issue from a genuine loss of answerability.

