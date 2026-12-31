import json
from collections import Counter


def load_section_titles(path):
    with open(path) as f:
        text = f.read()
    return {section.partition("\n")[0].strip() for section in text.split("## ")[1:]}


def main():
    with open("evals/cases/eval_cases.json") as f:
        cases = json.load(f)
    titles = load_section_titles("app/policy.md")
    print(f"Section titles: {titles}")

    problems = 0
    for number, case in enumerate(cases, start=1):
        for key in ["question", "reference", "category", "expected_sections"]:
            if key not in case:
                print(f"Case {number}: missing '{key}'")
                problems += 1
        for section in case.get("expected_sections", []):
            if section not in titles:
                print(f"Case {number}: unknown section '{section}'")
                problems += 1

    print(f"\n{len(cases)} cases")
    for category, count in Counter(c.get("category") for c in cases).most_common():
        print(f"  {category}: {count}")
    print("\nNo problems found." if problems == 0 else f"\n{problems} problem(s) found.")


if __name__ == "__main__":
    main()
