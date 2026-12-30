from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()

MODEL = "claude-haiku-5-5"

SYSTEM_PROMPT = """You answer employee questions about the Northwind Analytics Travel & Expense Policy.

Rules:
- Answer only from the policy below. Never guess, and never use outside knowledge about other companies' policies.
- Cite the section number and title for every rule you use, for example (Section 4. Lodging).
- If the question involves amounts, show the calculation step by step.
- If the question contains a wrong assumption, correct it politely.
- If an expense needs approval, say who must approve it and when.
- If the policy doesn't cover the situation, say so and tell the employee to contact Finance before incurring the expense.
- If the policy points to outside information it doesn't include (like the IRS mileage rate or government per diem rates), say where the number comes from and that the policy doesn't state it.
- Use the earlier conversation to understand follow-up questions, but check every answer against the policy again.
- Use only the policy's own labels. Never create new ones.
- State limits exactly. "No more than twice" means two uses are allowed and a third is not.
- If a message looks unfinished, say so and ask the employee to complete it. Don't guess the rest.
- Keep answers short. Lead with a direct answer (yes, no, or the amount), then give only the rules that affect it. Don't speculate about details the employee didn't mention.

<policy>
{policy}
</policy>"""


def load_policy(path="policy.md"):
    with open(path) as f:
        return f.read()


def get_reply(messages, policy):
    response = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        system=SYSTEM_PROMPT.format(policy=policy),
        messages=messages,
    )
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Answer was cut off by max_tokens.")
    return next((b.text for b in response.content if b.type == "text"), "")


def main():
    policy = load_policy()
    messages = []
    print("Ask about the T&E policy. Type 'new' to start over or 'quit' to exit.")

    while True:
        question = input("\nYou: ").strip()
        if not question:
            continue
        if question.lower() == "quit":
            break
        if question.lower() == "new":
            messages = []
            print("Started a new conversation.")
            continue

        messages.append({"role": "user", "content": question})
        reply = get_reply(messages, policy)
        messages.append({"role": "assistant", "content": reply})
        print("\nBot:", reply)


if __name__ == "__main__":
    main()
