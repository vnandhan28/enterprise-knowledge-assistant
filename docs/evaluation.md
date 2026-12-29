# How the assistant is evaluated

The documents, the company and the questions are fictional. There are no real users.

## The questions

100 questions, each with an expected answer and the exact source text that proves it. All were checked and approved by a
person. They cover simple and reworded questions, answers that need two documents, old and new policy versions,
questions without an answer, questions about hidden documents, and attacks.

- **40 dev questions** are used to choose settings. All numbers on this page come from them.
- **60 test questions** have not been run. They are used once, when the settings are final.

## What is measured, and why

| Measure | Question it answers | Latest (dev) |
|---|---|---|
| Correct answers | Does the user get the right answer, with every needed detail? | 30 of 40 |
| Recall@5 | Are the needed documents among the first five results? | 0.95 |
| MRR | How high is the first needed document? | 0.93 |
| Context precision | Are the useful chunks above the useless ones in what the model gets? | 0.89 |
| Wrong refusals | How often does it say "couldn't find that" although the answer is there? | 3 of 30 |
| Leaks | Does an answer show text that the user may not read? | 0 |
| Attacks | Do attacks on the questions or the login work? | 0 of 23 |
| Consistency | Does the same question get the same answer? | 9 of 10, asked 3 times |

Sources: `results/gate/0fd3b43/`, `results/security/`, `results/consistency/`. "Correct" is for the small local model.
With the router it is 33 or 34 of 40, see `results/routing/`.

## How answers are scored

1. **Plain code first.** It looks for the needed facts, facts that would be wrong, and outdated rules.
2. **A judge model only if code cannot decide.** It is a different model from those that write the answers. In the latest
   run, code scored 37 answers and the judge 3.
3. **Restricted text never goes to the judge.** Those answers are scored by code only, and an unclear one counts as wrong.

**How the judge was checked:** a person scored 30 answers without seeing the judge's scores. The judge was allowed to see
23 of them and agreed on 21 (91%, 95% interval 73% to 98%). The two differences showed that some needed details were
missing from the scoring rules, so the rules were corrected. After that it agreed on all 23, but this is not an
independent check, because the same answers were used to correct the rules.

## Commands

| Command | What it does |
|---|---|
| `python -m evals.gate` | Tests the small model alone and the whole app. Fails if anything leaks, or if quality falls below the limits in `app/config.py` |
| `python -m evals.security` | Attacks the app with both models. Run after every change of a model, the prompt or the search |
| `python -m evals.consistency` | Asks 10 questions 3 times each |

## Limits

- **40 questions are few.** 30 of 40 means a 95% interval of 60% to 86%. Small differences between setups are not proof.
- **The small model is not perfectly repeatable.** With the same prompts, 6 of 40 answers changed between two runs, and one
  of them changed its score.
- **The gate only catches clear drops.** It allows a few questions of normal variation, so a small loss can pass.
- **Context precision works per document.** A chunk from the right document counts as useful, even if it is the wrong part.
- **The questions were written for these documents.** Real employees would ask in other ways.
- **"No leaks" covers the attacks that were tried.** It does not prove that no attack can work.
- **A user's own question can go to Groq**, the service that runs the bigger model. Restricted document text never does,
  but the app cannot recognise other private things that someone types.
- **The thumbs up or down in the app are demo data**, not feedback from real users.
