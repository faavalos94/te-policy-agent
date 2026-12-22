import json
from collections import defaultdict

from anthropic import Anthropic
from dotenv import load_dotenv

from policy_bot import (
    EMBED_MODEL,
    MODEL,
    embed_sections,
    format_sections,
    generate_answer,
    load_sections,
    rank_sections,
    vo,
)

load_dotenv()
client = Anthropic()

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

Policy sections the assistant was given:
{context}

Assistant's answer:
{answer}

Grade "pass" only if all of these are true:
- The answer includes every key fact in the reference answer. Wording can differ, and equivalent amounts count (for example, "$187.50" and "187.5 dollars").
- Nothing in the answer contradicts the reference answer.
- Any extra details are supported by the policy sections above.
- If the reference says the policy doesn't cover something, the answer does not invent a rule.
Explain your reasoning briefly in "reason" before giving the verdict."""


def judge(question, reference, answer, context):
    response = client.messages.create(
        model=MODEL,
        max_tokens=2000,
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


def main():
    with open("eval_cases.json") as f:
        cases = json.load(f)

    sections = load_sections("policy.md")
    embed_sections(sections)
    questions = [case["question"] for case in cases]
    query_vectors = vo.embed(questions, model=EMBED_MODEL, input_type="query").embeddings

    scores = defaultdict(lambda: [0, 0])  # category -> [passed, total]
    retrieval_hits = 0
    failures = []

    for case, query_vector in zip(cases, query_vectors):
        retrieved = rank_sections(query_vector, sections)
        titles = [s["title"] for s in retrieved]
        if all(section in titles for section in case["expected_sections"]):
            retrieval_hits += 1

        reply = generate_answer(case["question"], retrieved)
        verdict = judge(case["question"], case["reference"], reply, format_sections(retrieved))
        passed = verdict["verdict"] == "pass"

        scores[case["category"]][1] += 1
        if passed:
            scores[case["category"]][0] += 1
        else:
            failures.append({"case": case, "titles": titles, "reply": reply, "reason": verdict["reason"]})

        print(f"{'PASS' if passed else 'FAIL'}  [{case['category']}] {case['question'][:70]}")

    if failures:
        print("\n===== FAILURES =====")
        for f in failures:
            print(f"\nQ: {f['case']['question']}")
            print(f"  Expected sections: {f['case']['expected_sections']}")
            print(f"  Retrieved:         {f['titles']}")
            print(f"  Reference: {f['case']['reference']}")
            print(f"  Answer:    {f['reply']}")
            print(f"  Judge:     {f['reason']}")

    print("\n===== SCORES BY CATEGORY =====")
    total_passed = 0
    for category, (passed, total) in sorted(scores.items()):
        total_passed += passed
        print(f"  {category:<15} {passed}/{total}")
    print(f"\nAnswers correct:  {total_passed}/{len(cases)}")
    print(f"Retrieval found all expected sections: {retrieval_hits}/{len(cases)}")


if __name__ == "__main__":
    main()
