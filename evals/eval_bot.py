import json
import re
from collections import defaultdict

from anthropic import Anthropic
from dotenv import load_dotenv

from app.policy_bot import MODEL, get_reply, load_policy

load_dotenv()
client = Anthropic()

CASE_FILES = ["evals/cases/eval_cases.json", "evals/cases/eval_cases_hard.json", "evals/cases/eval_cases_round2.json", "evals/cases/eval_cases_feedback.json"]

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
    },
    "required": ["reason", "verdict"],
    "additionalProperties": False,
}

JUDGE_PROMPT = """You are grading an answer from a travel and expense policy assistant.

Earlier conversation:
{history}

Question: {question}

Reference answer (the key facts a correct answer must include):
{reference}

The full policy:
{policy}

Assistant's answer:
{answer}

Grade "pass" only if all of these are true:
- The answer includes every key fact in the reference answer. Wording can differ, and equivalent amounts count (for example, "$187.50" and "187.5 dollars").
- Nothing in the answer contradicts the reference answer.
- Any extra details are supported by the policy.
- If the reference says the policy doesn't cover something, the answer does not invent a rule.
Explain your reasoning briefly in "reason" before giving the verdict."""


def judge(case, answer, policy):
    history = "\n".join(f"{m['role']}: {m['content']}" for m in case.get("history", []))
    response = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        messages=[
            {
                "role": "user",
                "content": JUDGE_PROMPT.format(
                    history=history or "(none)",
                    question=case["question"],
                    reference=case["reference"],
                    policy=policy,
                    answer=answer,
                ),
            }
        ],
        output_config={"format": {"type": "json_schema", "schema": JUDGE_SCHEMA}},
    )
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Judge reply was cut off by max_tokens.")
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)


def missing_citations(answer, expected_sections):
    missing = []
    for section in expected_sections:
        number, _, name = section.partition(". ")
        if not re.search(rf"Section {number}\b", answer) and name not in answer:
            missing.append(section)
    return missing


def load_cases():
    cases = []
    for path in CASE_FILES:
        with open(path) as f:
            cases += json.load(f)
    return cases


def main():
    cases = load_cases()
    policy = load_policy()

    scores = defaultdict(lambda: [0, 0])  # category -> [passed, total]
    failures = []
    citation_misses = []

    for case in cases:
        messages = case.get("history", []) + [{"role": "user", "content": case["question"]}]
        reply = get_reply(messages, policy)
        verdict = judge(case, reply, policy)
        passed = verdict["verdict"] == "pass"

        scores[case["category"]][1] += 1
        if passed:
            scores[case["category"]][0] += 1
        else:
            failures.append({"case": case, "reply": reply, "reason": verdict["reason"]})

        missing = missing_citations(reply, case["expected_sections"])
        if missing:
            citation_misses.append(f"{case['question']}\n    not cited: {missing}")

        print(f"{'PASS' if passed else 'FAIL'}  [{case['category']}] {case['question'][:70]}")

    if failures:
        print("\n===== FAILURES =====")
        for f in failures:
            print(f"\nQ: {f['case']['question']}")
            print(f"  Reference: {f['case']['reference']}")
            print(f"  Answer:    {f['reply']}")
            print(f"  Judge:     {f['reason']}")

    if citation_misses:
        print("\n===== MISSING CITATIONS =====")
        for miss in citation_misses:
            print(miss)

    print("\n===== SCORES BY CATEGORY =====")
    total_passed = 0
    for category, (passed, total) in sorted(scores.items()):
        total_passed += passed
        print(f"  {category:<15} {passed}/{total}")
    print(f"\nAnswers correct:  {total_passed}/{len(cases)}")
    print(f"Cited all expected sections: {len(cases) - len(citation_misses)}/{len(cases)}")


if __name__ == "__main__":
    main()
