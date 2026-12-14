from pathlib import Path

import pytest

from app.knowledge_loader import KnowledgeLoadError, load_knowledge_base

REAL_KB_DIR = Path(__file__).resolve().parent.parent / "knowledge"


def test_real_knowledge_base_loads_and_enforces_honesty_and_policy() -> None:
    kb = load_knowledge_base(REAL_KB_DIR)

    assert kb.profile.name == "Bruno R. Pianca"
    assert kb.profile.years_experience >= 6
    assert len(kb.cases.cases) == 4
    assert {c.slug for c in kb.cases.cases} == {"g30", "epigene", "primo", "obruno"}
    assert all(c.nda_safe for c in kb.cases.cases)

    # Honest English level must remain elementary
    en_lang = next(lang for lang in kb.profile.languages if lang.code == "en")
    assert en_lang.level == "elementary"

    # Commercial no-currency policy must stay enabled
    assert kb.services.pricing_policy.never_quote_currency is True
    assert set(kb.services.sizes.keys()) == {"P", "M", "G"}


def test_knowledge_loader_fails_fast_on_missing_file(tmp_path: Path) -> None:
    with pytest.raises(KnowledgeLoadError, match="not found"):
        load_knowledge_base(tmp_path)


def test_knowledge_loader_fails_fast_on_invalid_schema(tmp_path: Path) -> None:
    for yaml_file in REAL_KB_DIR.glob("*.yaml"):
        (tmp_path / yaml_file.name).write_text(
            yaml_file.read_text(encoding="utf-8"), encoding="utf-8"
        )

    # Corrupt profile.yaml removing required fields
    (tmp_path / "profile.yaml").write_text("name: ''\n", encoding="utf-8")
    with pytest.raises(KnowledgeLoadError, match="Schema validation failed"):
        load_knowledge_base(tmp_path)
