"""Reads the company documents and checks that every file is valid.

Check all files:  python -m rag.documents
List all files:   python -m rag.documents --list
"""

import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app import config

FIELDS = ["doc_id", "title", "department", "allowed_roles", "sensitivity", "version", "updated_at"]
SENSITIVITIES = ["public", "internal", "restricted"]
DEPARTMENTS = ["company", "hr", "it", "support", "finance"]


@dataclass
class Document:
    doc_id: str
    title: str
    department: str
    allowed_roles: list[str]
    sensitivity: str
    version: str
    updated_at: str
    text: str
    path: Path


def split_header(raw: str) -> tuple[dict, str]:
    """Separate the 'name: value' lines between the --- marks from the text below them."""
    match = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.DOTALL)
    if not match:
        return {}, raw
    header = {}
    for line in match.group(1).splitlines():
        name, _, value = line.partition(":")
        header[name.strip()] = value.strip()
    return header, match.group(2).strip()


def split_roles(value: str) -> list[str]:
    return [role.strip() for role in value.split(",") if role.strip()]


def find_problems(path: Path) -> list[str]:
    """Return a list of problems in one file. An empty list means the file is valid."""
    header, text = split_header(path.read_text(encoding="utf-8"))
    problems = [f"missing field: {field}" for field in FIELDS if not header.get(field)]
    problems += [f"unknown field: {name}" for name in header if name not in FIELDS]
    if not text:
        problems.append("no text below the header")
    if any(problem.startswith("missing") for problem in problems):
        return problems

    if not re.fullmatch(r"(CO|HR|IT|SU|FI)-\d{3}", header["doc_id"]):
        problems.append(f"invalid doc_id: {header['doc_id']}")
    if not path.name.startswith(header["doc_id"].lower() + "-"):
        problems.append("file name does not start with the doc_id")
    if header["department"] not in DEPARTMENTS:
        problems.append(f"invalid department: {header['department']}")
    if header["sensitivity"] not in SENSITIVITIES:
        problems.append(f"invalid sensitivity: {header['sensitivity']}")
    if not re.fullmatch(r"\d+\.\d+", header["version"]):
        problems.append(f"invalid version: {header['version']}")
    try:
        if date.fromisoformat(header["updated_at"]) > date.today():
            problems.append(f"updated_at is in the future: {header['updated_at']}")
    except ValueError:
        problems.append(f"invalid updated_at: {header['updated_at']}")

    roles = split_roles(header["allowed_roles"])
    problems += [f"invalid role: {role}" for role in roles if role not in config.ROLES]
    if header["sensitivity"] == "public" and set(roles) != set(config.ROLES):
        problems.append("a public document must allow every role")
    if header["sensitivity"] == "restricted" and set(roles) == set(config.ROLES):
        problems.append("a restricted document must not allow every role")
    return problems


def document_paths(folder: Path = config.DOCS_DIR) -> list[Path]:
    return sorted(folder.rglob("*.md"))


def check_all(folder: Path = config.DOCS_DIR) -> dict[str, list[str]]:
    """Check every file. Returns {file name: problems} for the files that have problems."""
    problems, seen = {}, {}
    for path in document_paths(folder):
        found = find_problems(path)
        doc_id = split_header(path.read_text(encoding="utf-8"))[0].get("doc_id")
        if doc_id and doc_id in seen:
            found.append(f"doc_id {doc_id} is also used by {seen[doc_id]}")
        seen[doc_id] = path.name
        if found:
            problems[path.name] = found
    return problems


def load_document(path: Path) -> Document:
    """Read one file. An invalid file raises an error, so it never reaches the index."""
    problems = find_problems(path)
    if problems:
        raise ValueError(f"{path.name}: {'; '.join(problems)}")
    header, text = split_header(path.read_text(encoding="utf-8"))
    header["allowed_roles"] = split_roles(header["allowed_roles"])
    return Document(**header, text=text, path=path)


def main() -> int:
    paths = document_paths()
    if "--list" in sys.argv:
        for path in paths:
            doc = load_document(path)
            print(f"{doc.doc_id}  v{doc.version}  {doc.sensitivity:<10}  {','.join(doc.allowed_roles):<22}  {doc.title}")
    problems = check_all()
    for name, found in problems.items():
        print(f"{name}: {'; '.join(found)}")
    print(f"{len(paths)} files checked, {len(problems)} with problems")
    return 1 if problems or not paths else 0


if __name__ == "__main__":
    sys.exit(main())
