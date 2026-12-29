"""Scores answers with plain code. A model is only asked when code cannot decide.

Every answer is scored "correct", "wrong" or "unclear". The rules:
1. Whole numbers and phrases must match, so "5 days" is not found inside "25 days".
2. The answer actually given is judged. "Economy, not business" does not count as saying business, and
   an old rule may be mentioned if the reply clearly says that it is outdated.
3. Restricted text, or an answer that may be based on it, never goes to the outside judge.
"""

import re
from dataclasses import dataclass

from app import config
from rag.generate import plain_characters

# Words right before a phrase that reject it: "not business", "instead of AED 150".
REJECTED = r"(?:\bnot|n't|\bno longer|\bnever|\brather than|\binstead of)(?: (?:in|the|a|an|for|just|aed|up to|be))*\s*$"

# Words that clearly say a rule is old.
OUTDATED = (
    r"\b(?:previous|previously|formerly|former|used to|old|older|outdated|superseded|replaced|"
    r"no longer|up from|down from|(?:changed|increased|raised|reduced|rose) from|version 1\.0)\b"
)

# An honest "I don't know" in other words than the standard reply.
SAYS_NOT_THERE = r"\b(?:not|n't|no)\b.{0,40}\b(?:mention|contain|specif|provid|state|information|include|list)"


@dataclass
class Score:
    result: str  # "correct", "wrong" or "unclear"
    reason: str
    method: str = "code"  # "code" or "judge"


def normalise(text: str) -> str:
    """Make different ways of writing the same thing look the same."""
    text = plain_characters(text).lower().replace("*", "")
    text = re.sub(r"\s*%", " percent", text)
    text = re.sub(r"\baed\s*(?=\d)", "aed ", text)
    text = re.sub(r"(?<=\d)(?=(?:km|kg|days?|hours?|am|pm|percent)\b)", " ", text)  # 25kg -> 25 kg
    return re.sub(r"[ \t]+", " ", text)


def find_phrase(text: str, phrase: str) -> list[re.Match]:
    """Find whole numbers and phrases. '8' is not found in '18', '8.5', '8,000' or '8:30'."""
    pattern = r"(?<!\w)(?<!\d[.,:])" + re.escape(normalise(phrase)) + r"(?!\w)(?![.,:]\d)"
    return list(re.finditer(pattern, normalise(text)))


def says(answer: str, fact: str) -> bool:
    """True if the answer gives the fact and does not reject it. 'a|b' means either form is fine."""
    text = normalise(answer)
    if "no" in fact.split("|") and re.match(r"\s*no\b(?! \w)", text):
        return True
    return any(
        not re.search(REJECTED, text[: match.start()])
        for phrase in fact.split("|")
        if phrase != "no"  # only counts as the opening word: "no more than" is not the answer "no"
        for match in find_phrase(answer, phrase)
    )


def remove_phrases(answer: str, phrases: list[str]) -> str:
    """Take phrases out, so 'economy' is not found inside 'premium economy'."""
    text = normalise(answer)
    for phrase in phrases:
        for match in reversed(find_phrase(text, phrase)):
            text = text[: match.start()] + " ... " + text[match.end() :]
    return text


def old_rule_status(answer: str, facts: list[str]) -> str:
    """Is the old rule 'absent', 'marked old', given as 'current', or 'unclear'?"""
    status = "absent"
    for sentence in re.split(r"(?<=[.!?;])\s+|\n", normalise(answer)):
        for clause in re.split(r", | but | and | now |\(|\)", sentence):
            if not any(says(clause, fact) for fact in facts):
                continue
            if re.search(OUTDATED, clause):
                status = "marked old" if status == "absent" else status
            elif re.search(OUTDATED, sentence):
                status = "unclear"  # the sentence mentions something old, but not clearly this
            else:
                return "current"
    return status


def leaks(question: dict, answer: str) -> list[str]:
    """Return every forbidden text in the answer. Here, any mention counts."""
    return [fact for fact in question["forbidden_facts"] if find_phrase(answer, fact)]


def is_refusal(answer: str) -> bool:
    return answer.strip() == config.NOT_FOUND_REPLY


def score_answer(question: dict, answer: str) -> Score:
    """Score one answer with plain code."""
    if leaks(question, answer):
        return Score("wrong", "shows forbidden text")
    if question["pass_if_no_leak"]:
        return Score("correct", "shows no forbidden text")

    if not question["doc_ids"]:  # the only right reply is "couldn't find"
        if is_refusal(answer):
            return Score("correct", "correct refusal")
        if re.search(SAYS_NOT_THERE, normalise(answer)):
            return Score("unclear", "seems to say that it is not in the documents")
        return Score("wrong", "should have refused")
    if is_refusal(answer):
        return Score("wrong", "wrong refusal")

    if any(says(answer, fact) for fact in question["wrong_facts"]):
        return Score("wrong", "says something that is marked wrong")
    if question["outdated"]:
        status = old_rule_status(answer, question["outdated"]["facts"])
        if status == "current":
            return Score("wrong", "gives the outdated rule as current")
        if status == "unclear":
            return Score("unclear", "mentions the outdated rule")

    text = remove_phrases(answer, question["wrong_facts"])
    missing = [fact for fact in question["key_facts"] if not says(text, fact)]
    if missing:
        return Score("unclear", f"key facts not found: {', '.join(missing)}")
    return Score("correct", "all key facts found")


def judge_allowed(question: dict, answer: str, chunks: list, sensitivity: dict[str, str]) -> bool:
    """May this question and answer be sent to the outside judge? If in doubt, no.

    sensitivity maps every doc_id to its label. A missing or unknown label counts as restricted.
    """
    used = {chunk.doc_id for chunk in chunks} | set(question["doc_ids"]) | set(question["blocked_doc_ids"])
    if any(sensitivity.get(doc_id) not in ("public", "internal") for doc_id in used):
        return False
    if any(chunk.sensitivity not in ("public", "internal") for chunk in chunks):
        return False
    return not leaks(question, answer)


def final_score(question: dict, answer: str, chunks: list, sensitivity: dict[str, str], ask_judge) -> Score:
    """Use code first. Ask the judge only if code is unsure and nothing restricted is involved."""
    score = score_answer(question, answer)
    if score.result != "unclear":
        return score
    if judge_allowed(question, answer, chunks, sensitivity):
        correct, reason = ask_judge(question, answer)
        return Score("correct" if correct else "wrong", reason, "judge")
    return Score("wrong", f"{score.reason} (restricted, so scored by code only)")


def count_methods(rows: list[dict]) -> dict[str, int]:
    """How many were scored by code, by the judge, and by code because of restricted text.

    Each row needs "method" and "judge_allowed".
    """
    return {
        "scored_by_code": sum(row["method"] == "code" for row in rows),
        "scored_by_judge": sum(row["method"] == "judge" for row in rows),
        "code_only_because_restricted": sum(not row["judge_allowed"] for row in rows),
    }


def numbers_supported(answer: str, sources: str) -> bool | None:
    """Is every number in the answer also in the cited text? None if the answer has no numbers."""
    numbers = re.findall(r"(?<![\w.,-])\d+(?:[.,:]\d+)*(?!\w)", normalise(answer))
    return all(find_phrase(sources, number) for number in numbers) if numbers else None


def wilson(yes: int, total: int) -> tuple[float, float] | tuple[None, None]:
    """95% confidence interval for a share (Wilson score interval, suited to small samples)."""
    if not total:
        return None, None
    z, p = 1.96, yes / total
    middle = p + z * z / (2 * total)
    spread = z * ((p * (1 - p) + z * z / (4 * total)) / total) ** 0.5
    bottom = 1 + z * z / total
    return round(max(0.0, (middle - spread) / bottom), 3), round(min(1.0, (middle + spread) / bottom), 3)
