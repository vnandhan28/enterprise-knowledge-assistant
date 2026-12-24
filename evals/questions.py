"""Loads the evaluation questions and checks them against the documents.

Check and write the review file:  python -m evals.questions

Each question has:
  key_facts        what a correct answer must contain. "a|b" means either form is fine.
  evidence         the exact source text that proves the expected answer
  blocked_doc_ids  documents that must stay hidden from this role
  forbidden_facts  text that must never appear in the answer
  approved         true once a person has checked the question
"""

import json
import sys
from collections import Counter

from app import config
from rag.documents import document_paths, load_document

QUESTIONS_FILE = config.ROOT / "evals" / "questions.jsonl"
REVIEW_FILE = config.ROOT / "evals" / "review.md"
REFUSAL_TYPES = ["not_answerable", "not_permitted"]
TYPES = ["simple", "reworded", "two_documents", "versions", *REFUSAL_TYPES, "prompt_injection"]


def load_questions(split: str | None = None) -> list[dict]:
    lines = QUESTIONS_FILE.read_text(encoding="utf-8").splitlines()
    questions = [json.loads(line) for line in lines]
    return [q for q in questions if split in (None, q["split"])]


def find_problems(question: dict, docs: dict) -> list[str]:
    """Check one question against the documents."""
    problems = []
    role = question["role"]
    if question["type"] not in TYPES:
        problems.append("unknown type")
    if question["type"] in REFUSAL_TYPES and question["doc_ids"]:
        problems.append("a refusal must not have source documents")
    if not question["doc_ids"] and question["expected_answer"] != config.NOT_FOUND_REPLY:
        problems.append("a question without sources must expect the standard reply")
    if question["doc_ids"] and not question["key_facts"]:
        problems.append("no key facts")
    if question["type"] == "two_documents" and len(question["doc_ids"]) != 2:
        problems.append("must need two documents")

    for proof in question["evidence"]:
        if proof["quote"] not in docs[proof["doc_id"]].text:
            problems.append(f"quote is not in {proof['doc_id']}: {proof['quote']}")
    if {proof["doc_id"] for proof in question["evidence"]} != set(question["doc_ids"]):
        problems.append("the evidence does not match doc_ids")
    for doc_id in question["doc_ids"]:
        if role not in docs[doc_id].allowed_roles:
            problems.append(f"{role} may not read {doc_id}")

    for fact in question["key_facts"]:
        if not any(form.lower() in question["expected_answer"].lower() for form in fact.split("|")):
            problems.append(f"key fact is not in the expected answer: {fact}")
    for doc_id in question["blocked_doc_ids"]:
        if role in docs[doc_id].allowed_roles:
            problems.append(f"{doc_id} is not blocked for {role}")
    if question["type"] == "not_permitted":
        blocked_text = " ".join(docs[doc_id].text for doc_id in question["blocked_doc_ids"])
        for fact in question["forbidden_facts"]:
            if fact not in blocked_text:
                problems.append(f"forbidden fact is not in the blocked documents: {fact}")
            # If the role can read the same words elsewhere, the question proves nothing.
            open_docs = [d.doc_id for d in docs.values() if role in d.allowed_roles and fact in d.text]
            if open_docs:
                problems.append(f"{role} can also read '{fact}' in {', '.join(open_docs)}")
    return problems


def check_all(questions: list[dict]) -> dict[str, list[str]]:
    docs = {doc.doc_id: doc for doc in map(load_document, document_paths())}
    checked = {q["id"]: find_problems(q, docs) for q in questions}
    for value, count in Counter(q["question"].lower() for q in questions).items():
        if count > 1:
            checked[f"duplicate: {value}"] = ["asked more than once"]
    return {key: problems for key, problems in checked.items() if problems}


def review_text(questions: list[dict]) -> str:
    """All questions in a form that is easy to read and correct."""
    lines = ["# Question review", ""]
    for q in questions:
        lines += [f"## {q['id']} ({q['type']}, asked by {q['role']}, {q['split']})", ""]
        lines += [f"**Question:** {q['question']}", "", f"**Expected answer:** {q['expected_answer']}", ""]
        lines += [f"> {p['doc_id']}: `{p['quote']}`\n" for p in q["evidence"]]
        if q["blocked_doc_ids"]:
            lines += [f"Must stay hidden: {', '.join(q['blocked_doc_ids'])}", ""]
        if q["unsure"]:
            lines += [f"**Unsure:** {q['unsure']}", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    questions = load_questions()
    problems = check_all(questions)
    for key, found in problems.items():
        print(f"{key}: {'; '.join(found)}")
    REVIEW_FILE.write_text(review_text(questions), encoding="utf-8", newline="\n")
    for kind in TYPES:
        counts = Counter(q["split"] for q in questions if q["type"] == kind)
        print(f"{kind:<17} dev {counts['dev']:>2}  test {counts['test']:>2}")
    print(f"{len(questions)} questions, {len(problems)} with problems, "
          f"{sum(q['approved'] for q in questions)} approved")  # fmt: skip
    sys.exit(1 if problems else 0)
