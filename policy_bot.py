import math

import voyageai
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()
vo = voyageai.Client()

MODEL = "claude-haiku-5-5"
EMBED_MODEL = "voyage-4-lite"
TOP_K = 3
RETRIEVAL_MODE = "top3_plus"  # "top3", "top3_plus", or "full"
ALWAYS_INCLUDE = ["1. Purpose and Scope", "12. Exceptions"]

SYSTEM_PROMPT = """You answer employee questions about the Northwind Analytics Travel & Expense Policy.

Rules:
- Answer only from the policy sections provided. Never guess, and never use outside knowledge about other companies' policies.
- Cite the section number and title for every rule you use, for example (Section 4. Lodging).
- If the question involves amounts, show the calculation step by step.
- If the question contains a wrong assumption, correct it politely.
- If an expense needs approval, say who must approve it and when.
- If the policy doesn't cover the situation, say so and tell the employee to contact Finance before incurring the expense.
- If the policy points to outside information it doesn't include (like the IRS mileage rate or government per diem rates), say where the number comes from and that the policy doesn't state it.
- Keep answers short. Lead with a direct answer (yes, no, or the amount), then explain."""


def load_sections(path):
    with open(path) as f:
        text = f.read()

    sections = []
    for part in text.split("## ")[1:]:
        title, _, body = part.partition("\n")
        sections.append({"title": title.strip(), "text": body.strip()})
    return sections


def embed_sections(sections):
    # Runs once at startup. After this, sections are only read, never changed.
    texts = [f"{s['title']}\n{s['text']}" for s in sections]
    result = vo.embed(texts, model=EMBED_MODEL, input_type="document")
    for section, vector in zip(sections, result.embeddings):
        section["embedding"] = vector


def cosine_similarity(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    length_a = math.sqrt(sum(x * x for x in a))
    length_b = math.sqrt(sum(y * y for y in b))
    return dot / (length_a * length_b)


def embed_query(question):
    return vo.embed([question], model=EMBED_MODEL, input_type="query").embeddings[0]


def rank_sections(query_vector, sections, k=TOP_K):
    scored = [(cosine_similarity(query_vector, s["embedding"]), s) for s in sections]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [section for _, section in scored[:k]]


def select_sections(query_vector, sections, mode=RETRIEVAL_MODE):
    if mode == "full":
        return sections

    selected = rank_sections(query_vector, sections)
    if mode == "top3_plus":
        found = [s["title"] for s in selected]
        selected += [s for s in sections if s["title"] in ALWAYS_INCLUDE and s["title"] not in found]
    return selected


def format_sections(sections):
    return "\n\n".join(f"## {s['title']}\n{s['text']}" for s in sections)


def generate_answer(question, retrieved):
    response = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Policy sections:\n\n{format_sections(retrieved)}\n\nEmployee question: {question}",
            }
        ],
    )
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Answer was cut off by max_tokens.")
    return next((b.text for b in response.content if b.type == "text"), "")


def answer(question, sections):
    retrieved = select_sections(embed_query(question), sections)
    return generate_answer(question, retrieved), retrieved


def main():
    sections = load_sections("policy.md")
    embed_sections(sections)
    print(f"Loaded {len(sections)} policy sections. Type 'quit' to exit.")

    while True:
        question = input("\nQuestion: ")
        if question.strip().lower() == "quit":
            break
        reply, retrieved = answer(question, sections)
        print(f"  [sections: {[s['title'] for s in retrieved]}]")
        print(reply)


if __name__ == "__main__":
    main()
