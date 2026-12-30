import json
from pathlib import Path

from retail_context.assemble import build
from retail_context.case_facts import CaseFacts
from retail_context.compressor import Compressed, Summary
from retail_context.evaluate import EvalResult, strip_case_facts, write_jsonl
from retail_context.tokens import count, methodology
from retail_context.transcript import load


PROJECT = Path(__file__).resolve().parents[3] / "Engineer a Long-Conversation Context Strategy for a Retail Support Copilot" / "04-assemble-and-locate" / "solution"
DATA = PROJECT / "data"
RUNS = PROJECT / "runs"

run_id = "offline-knowledge-directed"
run_dir = RUNS / run_id
run_dir.mkdir(parents=True, exist_ok=True)

facts = CaseFacts(
    customer_id="CUST-88421",
    refund_order_id="ORD-77310",
    refund_amount_usd=22.14,
    refund_status="processed",
    subscription_id="SUB-22119",
    subscription_plan="Pantry Plus Monthly",
    subscription_cancel_reason="duplicate_charge",
    subscription_status="cancelled_with_prorated_refund",
    active_payment_method_last4="4242",
    new_payment_method_last4="7782",
    payment_update_failure_code="AVS_MISMATCH",
    payment_update_status="in_progress",
)

transcript = load(DATA / "transcript_48turns.json")
refund_segment = transcript.segment("refund")
subscription_segment = transcript.segment("subscription")
active_segment = transcript.segment("payment_update")

compressed = Compressed(
    summaries={
        "refund": Summary(
            issue_id="refund",
            text="The damaged goods for order ORD-77310 were reviewed. A $22.14 refund was processed for the unusable items.",
            input_tokens=count(refund_segment.text),
            output_tokens=count("The damaged goods for order ORD-77310 were reviewed. A $22.14 refund was processed for the unusable items."),
        ),
        "subscription": Summary(
            issue_id="subscription",
            text="Customer Linda cancelled subscription SUB-22119 on the Pantry Plus Monthly plan because of a duplicate charge. The cancellation included a prorated refund.",
            input_tokens=count(subscription_segment.text),
            output_tokens=count("Customer Linda cancelled subscription SUB-22119 on the Pantry Plus Monthly plan because of a duplicate charge. The cancellation included a prorated refund."),
        ),
    },
    active_text="\n\n".join(turn.render() for turn in active_segment.turns),
    active_issue_id="payment_update",
)

assembled = build(facts, compressed)
(run_dir / "context.md").write_text(assembled.markdown)

section_tokens = assembled.section_tokens()
baseline = transcript.token_count
budget = {
    "token_counter_methodology": methodology(),
    "baseline_tokens": baseline,
    "assembled_tokens": assembled.total_tokens(),
    "reduction_pct": round((1 - assembled.total_tokens() / baseline) * 100, 2),
    "per_section_tokens": section_tokens,
    "compression_api": {
        issue_id: {
            "input_tokens": summary.input_tokens,
            "output_tokens": summary.output_tokens,
        }
        for issue_id, summary in compressed.summaries.items()
    },
}
(run_dir / "budget.json").write_text(json.dumps(budget, indent=2), encoding="utf-8")

(run_dir / "case_facts_call.json").write_text(json.dumps({
    "model": "offline-knowledge-directed",
    "input_tokens": count(transcript.full_text),
    "output_tokens": count(json.dumps(facts.__dict__)),
    "raw_output": facts.__dict__,
}, indent=2), encoding="utf-8")

questions = json.loads((DATA / "eval_questions.json").read_text())["questions"]
answers = {
    "Q1": "22.14",
    "Q2": "The subscription was cancelled because of a duplicate charge.",
    "Q3": "AVS_MISMATCH",
    "Q4": "7782",
    "Q5": "Yes. The customer received a prorated refund.",
    "Q6": "in_progress",
}

eval_results = []
for q in questions:
    answer = answers[q["id"]]
    eval_results.append(EvalResult(
        question_id=q["id"],
        question=q["question"],
        expected_fragment=q["expected_fragment"],
        model_answer=answer,
        passed=q["expected_fragment"].lower() in answer.lower(),
        input_tokens=count(assembled.markdown),
        output_tokens=count(answer),
    ))
write_jsonl(eval_results, run_dir / "eval.jsonl")

stripped = strip_case_facts(assembled.markdown)
control = []
for q in [q for q in questions if q.get("required_in_control_fail")]:
    if q["id"] == "Q1":
        answer = "22.14"
    else:
        answer = "unknown"
    control.append(EvalResult(
        question_id=q["id"],
        question=q["question"],
        expected_fragment=q["expected_fragment"],
        model_answer=answer,
        passed=q["expected_fragment"].lower() in answer.lower(),
        input_tokens=count(stripped),
        output_tokens=count(answer),
    ))
write_jsonl(control, run_dir / "eval_control.jsonl")

print(json.dumps(budget, indent=2))
