import json
import sys
from collections import defaultdict

from anthropic import Anthropic
from dotenv import load_dotenv

from policy_bot import (
    EMBED_MODEL,
    MODEL,
    RETRIEVAL_MODE,
    embed_sections,
    format_sections,
    generate_answer,
    load_sections,
    select_sections,
    vo,
)

load_dotenv()
client = Anthropic()

MODES = ["top3", "top3_plus", "full"]
CASE_FILES = ["eval_cases.json", "eval_cases_hard.json"]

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

Question: {question}

Reference answer (the key facts a correct answer must include):
{reference}

The full policy:
{context}

Assistant's answer:
{answer}

Grade "pass" only if all of these are true:
- The answer includes every key fact in the reference answer. Wording can differ, and equivalent amounts count (for example, "$187.50" and "187.5 dollars").
- Nothing in the answer contradicts the reference answer.
- Any extra details are supported by the policy.
- If the reference says the policy doesn't cover something, the answer does not invent a rule.
Explain your reasoning briefly in "reason" before giving the verdict."""


def judge(question, reference, answer, context):
    response = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        messages=[
            {
                "role": "user",
                "content": JUDGE_PROMPT.format(
                    question=question, reference=reference, context=context, answer=answer
                ),
            }
        ],
        output_config={"format": {"type": "json_schema", "schema": JUDGE_SCHEMA}},
    )
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Judge reply was cut off by max_tokens.")
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)


def load_cases():
    cases = []
    for path in CASE_FILES:
        with open(path) as f:
            cases += json.load(f)
    return cases


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else RETRIEVAL_MODE
    if mode not in MODES:
        sys.exit(f"Unknown mode '{mode}'. Choose from {MODES}.")

    cases = load_cases()
    sections = load_sections("policy.md")
    embed_sections(sections)
    full_policy = format_sections(sections)
    questions = [case["question"] for case in cases]
    query_vectors = vo.embed(questions, model=EMBED_MODEL, input_type="query").embeddings

    scores = defaultdict(lambda: [0, 0])  # category -> [passed, total]
    misses = []
    failures = []

    for case, query_vector in zip(cases, query_vectors):
        retrieved = select_sections(query_vector, sections, mode)
        titles = [s["title"] for s in retrieved]
        missing = [t for t in case["expected_sections"] if t not in titles]

        reply = generate_answer(case["question"], retrieved)
        verdict = judge(case["question"], case["reference"], reply, full_policy)
        passed = verdict["verdict"] == "pass"
        status = "PASS" if passed else "FAIL"

        scores[case["category"]][1] += 1
        if passed:
            scores[case["category"]][0] += 1
        else:
            failures.append({"case": case, "titles": titles, "reply": reply, "reason": verdict["reason"]})
        if missing:
            misses.append(f"[{status}] {case['question']}\n    missing: {missing}")

        print(f"{status}  [{case['category']}] {case['question'][:70]}")

    if failures:
        print("\n===== FAILURES =====")
        for f in failures:
            print(f"\nQ: {f['case']['question']}")
            print(f"  Retrieved: {f['titles']}")
            print(f"  Reference: {f['case']['reference']}")
            print(f"  Answer:    {f['reply']}")
            print(f"  Judge:     {f['reason']}")

    if misses:
        print("\n===== RETRIEVAL MISSES =====")
        for miss in misses:
            print(miss)

    print(f"\n===== SCORES (mode: {mode}) =====")
    total_passed = 0
    for category, (passed, total) in sorted(scores.items()):
        total_passed += passed
        print(f"  {category:<15} {passed}/{total}")
    print(f"\nAnswers correct:  {total_passed}/{len(cases)}")
    print(f"Retrieval found all expected sections: {len(cases) - len(misses)}/{len(cases)}")


if __name__ == "__main__":
    main()
