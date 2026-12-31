import sys

from evals.eval_bot import judge, load_cases
from app.policy_bot import get_reply, load_policy

RUNS = 10

if len(sys.argv) < 2:
    sys.exit('Usage: python -m evals.repeat_case "part of the question"')

search = sys.argv[1].lower()
policy = load_policy()
matches = [case for case in load_cases() if search in case["question"].lower()]
if not matches:
    sys.exit("No matching question found.")

for case in matches:
    messages = case.get("history", []) + [{"role": "user", "content": case["question"]}]
    passed = 0
    for _ in range(RUNS):
        verdict = judge(case, get_reply(messages, policy), policy)
        if verdict["verdict"] == "pass":
            passed += 1
        else:
            print(f"FAIL: {verdict['reason']}\n")
    print(f"{passed}/{RUNS} passed: {case['question']}\n")
