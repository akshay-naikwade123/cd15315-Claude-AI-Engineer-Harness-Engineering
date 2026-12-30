import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "Build a Claims Intake Agent with a stop_reason-Driven Loop" / "exercises" / "03-dynamic-decomposition" / "solution"))

from claims_intake.run import FIXTURE_DIR, POLICIES_PATH, RUNS_ROOT, _run_one, _summary_row, _write_summary
from claims_intake.pricing import estimate_cost_usd
from tests.fakes import FakeBlock, FakeClient, FakeMessages, FakeResponse, FakeUsage


def tool_response(turn: int, name: str, tool_input: dict, input_tokens: int = 180, output_tokens: int = 70):
    block = FakeBlock(type="tool_use", id=f"tu_{turn}", name=name, input=tool_input)
    return FakeResponse(
        content=[block],
        stop_reason="tool_use",
        usage=FakeUsage(input_tokens=input_tokens, output_tokens=output_tokens),
    )


def text_response(text: str, turn: int, input_tokens: int = 140, output_tokens: int = 35):
    return FakeResponse(
        content=[FakeBlock(type="text", text=text)],
        stop_reason="end_turn",
        usage=FakeUsage(input_tokens=input_tokens, output_tokens=output_tokens),
    )


policies = json.loads(POLICIES_PATH.read_text())
run_dir = Path("C:/cd15315-runs") / __import__("datetime").datetime.now().strftime("%Y%m%d_%H%M%S")
run_dir.mkdir(parents=True, exist_ok=True)
(run_dir / "traces").mkdir(exist_ok=True)
(run_dir / "queues").mkdir(exist_ok=True)

rows = []
total_input = 0
total_output = 0

for fx_path in sorted(FIXTURE_DIR.glob("claim_*.json")):
    fixture = json.loads(fx_path.read_text())
    (run_dir / "traces").mkdir(parents=True, exist_ok=True)
    (run_dir / "queues").mkdir(parents=True, exist_ok=True)
    claim_type = fixture["expected_type"]
    severity = fixture["expected_severity"]
    scripted = [
        tool_response(1, "lookup_policy", {"policy_id": fixture["policy_id"]}),
    ]

    if fixture["ambiguous"]:
        candidates = fixture.get("candidates", [])
        question = "Which source or location distinguishes the covered claim from the alternatives?"
        if fixture["claim_id"] == "claim_03_water_damage":
            question = "Was the water from your own plumbing or from a neighbor?"
        elif fixture["claim_id"] == "claim_04_neighbor_injury":
            question = "Did the injury occur on your property and was the walkway icy?"
        elif fixture["claim_id"] == "claim_07_tree_falls_on_car":
            question = "Was the car in your driveway and did the tree come from your own property?"
        elif fixture["claim_id"] == "claim_06_low_confidence_escalation":
            question = "Can you identify whether the damage came from a tree or neighbor's shed?"
        scripted.append(tool_response(2, "request_clarification", {
            "question": question,
            "ambiguity_between": candidates,
        }, 170, 60))
        turn = 3
    else:
        turn = 2

    scripted.append(tool_response(turn, "record_claim_fact", {
        "field": "initial_report",
        "value": fixture["initial_message"],
    }))
    turn += 1

    if fixture["expected_outcome"] == "routed":
        scripted.append(tool_response(turn, "classify_claim", {
            "claim_type": claim_type,
            "confidence": 0.92,
            "rationale": "Knowledge-directed classification from the fixture facts.",
        }))
        turn += 1
        scripted.append(tool_response(turn, "assess_severity", {
            "severity": severity,
            "rationale": "Knowledge-directed severity assessment from the fixture facts.",
        }))
        turn += 1
        scripted.append(tool_response(turn, "route_to_adjuster", {
            "queue": claim_type,
            "claim_summary": fixture["initial_message"],
        }))
    else:
        scripted.append(tool_response(turn, "escalate_to_human", {
            "reason": "low_confidence",
            "structured_summary": {
                "policy_id": fixture["policy_id"],
                "root_cause": "unresolved_ambiguity",
                "candidate_claim_types": fixture["candidates"],
                "case_facts": {"initial_report": fixture["initial_message"]},
                "recommended_action": "human review after emergency services clear the scene",
                "confidence": 0.42,
            },
        }))

    scripted.append(text_response("The claim has been processed to a terminal result.", turn + 1))

    client = FakeClient(messages=FakeMessages(scripted=scripted))
    trace_file = run_dir / "traces" / f"{fixture['claim_id']}.jsonl"
    trace_file.parent.mkdir(parents=True, exist_ok=True)
    trace_file.touch(exist_ok=True)
    (run_dir / "queues").mkdir(parents=True, exist_ok=True)
    result = _run_one(
        client=client,
        model="offline-knowledge-directed",
        fixture=fixture,
        policies=policies,
        run_dir=run_dir,
        max_input_tokens=500_000,
        max_wall_clock_s=180,
    )
    row = _summary_row("offline-knowledge-directed", result)
    rows.append(row)
    if result.state:
        total_input += result.state.total_input_tokens
        total_output += result.state.total_output_tokens
    print(json.dumps(row, sort_keys=True))

total_cost = estimate_cost_usd("offline-knowledge-directed", total_input, total_output)
summary = _write_summary(run_dir, "offline-knowledge-directed", rows, total_cost)
print(summary)
