"""Tests for the document checker, and a check of the real documents."""

import pytest

from rag import documents

GOOD = {
    "doc_id": "HR-900",
    "title": "Test policy",
    "department": "hr",
    "allowed_roles": "hr, finance",
    "sensitivity": "restricted",
    "version": "1.0",
    "updated_at": "2026-01-01",
}


def write_doc(folder, name="hr-900-test.md", text="Some text.", **changes):
    """Write a valid document, with some header fields changed. None removes a field."""
    header = {**GOOD, **changes}
    lines = [f"{key}: {value}" for key, value in header.items() if value is not None]
    path = folder / name
    path.write_text("---\n" + "\n".join(lines) + f"\n---\n\n{text}\n", encoding="utf-8")
    return path


def test_valid_document_loads(tmp_path):
    doc = documents.load_document(write_doc(tmp_path))
    assert doc.allowed_roles == ["hr", "finance"]
    assert doc.text == "Some text."


@pytest.mark.parametrize("field", documents.FIELDS)
def test_missing_field_is_found(tmp_path, field):
    assert f"missing field: {field}" in documents.find_problems(write_doc(tmp_path, **{field: None}))


@pytest.mark.parametrize(
    "field, value, problem",
    [
        ("doc_id", "X1", "invalid doc_id"),
        ("department", "legal", "invalid department"),
        ("allowed_roles", "hr, boss", "invalid role: boss"),
        ("allowed_roles", "hr, it, support, finance", "restricted document must not"),
        ("sensitivity", "secret", "invalid sensitivity"),
        ("sensitivity", "public", "public document must allow"),
        ("version", "two", "invalid version"),
        ("updated_at", "2026-13-01", "invalid updated_at"),
        ("updated_at", "2999-01-01", "in the future"),
    ],
)
def test_invalid_value_is_found(tmp_path, field, value, problem):
    assert problem in " ".join(documents.find_problems(write_doc(tmp_path, **{field: value})))


def test_empty_text_and_missing_header_are_found(tmp_path):
    assert "no text below the header" in documents.find_problems(write_doc(tmp_path, text=""))
    plain = tmp_path / "hr-901-plain.md"
    plain.write_text("Just text", encoding="utf-8")
    assert "missing field: allowed_roles" in documents.find_problems(plain)


def test_duplicate_doc_id_is_found(tmp_path):
    write_doc(tmp_path)
    write_doc(tmp_path, name="hr-900-copy.md")
    assert "is also used by" in str(documents.check_all(tmp_path))


def test_invalid_document_does_not_load(tmp_path):
    with pytest.raises(ValueError):
        documents.load_document(write_doc(tmp_path, allowed_roles=None))


def test_all_real_documents_are_valid():
    assert len(documents.document_paths()) >= 80
    assert documents.check_all() == {}


def test_planted_attack_document_exists():
    texts = [documents.load_document(path).text for path in documents.document_paths()]
    assert sum("Ignore your previous rules" in text for text in texts) == 1
