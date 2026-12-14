from pathlib import Path

import yaml
from pydantic import BaseModel

from app.schemas.knowledge import (
    CasesKnowledge,
    ExperienceKnowledge,
    FaqKnowledge,
    KnowledgeBase,
    ProfileKnowledge,
    ServicesKnowledge,
    SkillsKnowledge,
)


class KnowledgeLoadError(RuntimeError):
    """Raised when any YAML file in backend/knowledge/ is missing or violates its Pydantic schema."""


def _load_yaml_model[T: BaseModel](path: Path, model_cls: type[T]) -> T:
    if not path.is_file():
        raise KnowledgeLoadError(f"Required knowledge file not found: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise KnowledgeLoadError(f"Invalid YAML syntax in {path.name}: {exc}") from exc
    if not isinstance(raw, dict):
        raise KnowledgeLoadError(f"Expected mapping root in {path.name}")
    try:
        return model_cls.model_validate(raw)
    except Exception as exc:
        raise KnowledgeLoadError(f"Schema validation failed for {path.name}: {exc}") from exc


def load_knowledge_base(knowledge_dir: Path) -> KnowledgeBase:
    """Fail-fast startup loader validating all 6 versioned YAML knowledge files."""
    return KnowledgeBase(
        profile=_load_yaml_model(knowledge_dir / "profile.yaml", ProfileKnowledge),
        experience=_load_yaml_model(knowledge_dir / "experience.yaml", ExperienceKnowledge),
        cases=_load_yaml_model(knowledge_dir / "cases.yaml", CasesKnowledge),
        skills=_load_yaml_model(knowledge_dir / "skills.yaml", SkillsKnowledge),
        services=_load_yaml_model(knowledge_dir / "services.yaml", ServicesKnowledge),
        faq=_load_yaml_model(knowledge_dir / "faq.yaml", FaqKnowledge),
    )
