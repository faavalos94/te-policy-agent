# T&E Policy Assistant

A chat assistant that answers employee questions about a travel and expense policy and cites the section behind each answer.

**[Live demo](https://frankie-te.duckdns.org)** (access code on request) · Python, FastAPI, Claude API, SQLite, Docker, Caddy

I work on a finance team and deal with employee expenses, so I know how often policy questions turn on an exception, an approval, or a bit of math. This project handles those questions and sends people to Finance when the policy has no answer.

The company and its [policy](app/policy.md) are fictional. No employer data is used.

## Results

| Check | Result |
|---|---|
| Correct answers, 54 labeled questions, three final runs | 53, 53 and 54 |
| Answers citing the expected policy sections | 54 of 54 in each run |
| User testing | 3 testers, 27 questions |

The questions cover lookups, calculations, exceptions, rules from several sections, false assumptions, follow-ups, and topics the policy doesn't cover. An LLM judge compares each answer with a written reference answer and the full policy.

The two misses were different questions, and both were real mistakes. One answer opened with "Yes" before giving the rule that made the answer no. The other said an exception wasn't possible when the policy doesn't say that.

I improved the assistant using these same questions and corrected a few reference answers that were too strict or out of date. The scores show how well it handles known cases, not how accurate it would be on new ones.

## How it works

```mermaid
flowchart LR
    A[Browser] -->|HTTPS| B[Caddy]
    B --> C[FastAPI app]
    C -->|policy + conversation| D[Claude API]
    D -->|answer| C
    C --> E[(SQLite)]
```

Each request sends Claude the full policy and the conversation so far. The app checks an access code, limits usage, and saves conversations and ratings for review.

## What I learned

### Retrieval wasn't needed

The first version used embeddings to find the three most relevant sections. It missed the exceptions section, which applies to many questions but rarely sounds like any of them. I compared three approaches on 39 questions:

| Approach | Correct | All expected sections included |
|---|---|---|
| Top 3 sections | 37 | 34 |
| Top 3 plus two fixed sections | 38 | 38 |
| Full policy | 38 | 39 |

The scores are too close to name a winner, so I chose the full policy because it is the simplest. Retrieval would make sense again for a much longer policy or many documents. The earlier code is saved under the `retrieval-comparison` tag.

### Ratings missed the real problems

Testers gave 14 thumbs up and 2 thumbs down, one of which was a test click. Reading all 27 questions turned up more:

- **Four flawed answers**, none of which got a thumbs down.
- **Several policy gaps**, such as what happens after a third missing receipt.
- **At least six unfinished messages.** Testers said the return key on their phones sent them early, so on phones it now adds a new line.

I clarified the policy, fixed the message box, and added test cases based on what they found.

### Some fixes had no measurable effect

A round of prompt changes scored 106 of 108 before and 107 of 108 after (54 questions, run twice each time), which is within normal variation. One rule targeted a specific error, and the error came back anyway, so I removed the rule and clarified the policy wording instead. Asking that one question repeatedly didn't show a clear improvement either (19 of 20 correct before, 20 of 20 after).

## Limitations

- Answers can vary between runs, so an occasional mistake is still possible.
- The judge is the same model that writes the answers, and I checked its failures more closely than its passes.
- Three testers is a small group.
- Everyone shares one access code. A company version would need individual sign-in, a data retention policy, and a security review.
- The automated tests cover only the basics: page loading, access control, saving answers, and the per-minute limit.

## Run it locally

You need Python 3.10 or later and an [Anthropic API key](https://platform.claude.com). API usage costs money.

```bash
git clone https://github.com/faavalos94/te-policy-agent.git
cd te-policy-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file:

```
ANTHROPIC_API_KEY=your-key
ACCESS_CODE=any-code-you-choose
```

Start the app, then open http://127.0.0.1:8000:

```bash
fastapi dev app/main.py
```

Run the evaluation:

```bash
python -m evals.eval_bot
```

Run the tests (no API usage):

```bash
python -m pytest
```

## Main files

| File | Purpose |
|---|---|
| `app/main.py`, `app/index.html` | Web server and chat page |
| `app/policy_bot.py` | Prompt and Claude API call |
| `app/policy.md` | The fictional policy |
| `evals/eval_bot.py`, `evals/cases/` | Evaluation and labeled questions |
| `evals/check_cases.py` | Checks the original question file for missing fields and unknown sections |
| `evals/repeat_case.py` | Runs one question 10 times to see how often it passes |
| `tests/` | Automated tests for the web app |
| `scripts/review_all.py`, `scripts/review_feedback.py` | Review saved conversations and ratings |

## How I used AI

I built this with Claude as a coding mentor. It drafted most of the code, the starting policy, and most of the test questions. I typed in the code by hand instead of pasting it, so I would learn how each part works. I also chose the problem, decided how unclear policy rules should work, ran the evaluations and user testing, and deployed and operate the app.
