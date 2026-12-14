from collections.abc import Callable
from typing import Any, Literal

from app.agents.telemetry_context import current_trace_collector
from app.schemas.agent import UIAction
from app.schemas.knowledge import KnowledgeBase

_ALLOWED_UI_ACTIONS: dict[str, set[str]] = {
    "scroll_to": {"top", "projects", "contact"},
    "open_case": {"g30", "epigene", "primo", "obruno"},
    "prefill_handoff": {"contact"},
}


def _normalize_locale(locale: str) -> Literal["pt-BR", "en"]:
    return "en" if locale.lower().startswith("en") else "pt-BR"


def build_portfolio_tools(kb: KnowledgeBase) -> dict[str, Callable[..., dict[str, Any]]]:
    """Build deterministic Google ADK FunctionTools bound to the validated KnowledgeBase."""

    def get_career_profile(locale: str = "pt-BR") -> dict[str, Any]:
        """Return Bruno R. Pianca's complete career summary, work experience, education, availability, and language levels.

        WHEN TO USE: Whenever the visitor asks about Bruno's biography, experience timeline, previous companies,
        leadership history, education, availability, contact channels, or during any job-fit evaluation.
        WHEN NOT TO USE: Do not call for deep architecture of a single case study (use get_case_study instead).
        """
        loc = _normalize_locale(locale)
        return {
            "ok": True,
            "profile": {
                "name": kb.profile.name,
                "location": kb.profile.location.for_locale(loc),
                "headline": kb.profile.headline.for_locale(loc),
                "summary": kb.profile.summary.for_locale(loc),
                "years_experience": kb.profile.years_experience,
                "current_role": {
                    "company": kb.profile.current_role.company,
                    "title": kb.profile.current_role.title.for_locale(loc),
                    "since": kb.profile.current_role.since,
                },
                "availability": {
                    "roles": kb.profile.availability.open_to_roles.for_locale(loc),
                    "projects": kb.profile.availability.open_to_projects.for_locale(loc),
                },
                "languages": [
                    {
                        "name": lang.name.for_locale(loc),
                        "level": lang.level,
                        "honest_note": lang.honest_note.for_locale(loc),
                    }
                    for lang in kb.profile.languages
                ],
                "contact": kb.profile.contact.model_dump(),
            },
            "experiences": [
                {
                    "id": exp.id,
                    "company": exp.company,
                    "role": exp.role.for_locale(loc),
                    "period": exp.period.for_locale(loc),
                    "location": exp.location,
                    "highlights": exp.highlights.for_locale(loc),
                    "stack": exp.stack,
                }
                for exp in kb.experience.experiences
            ],
            "education": [
                {
                    "institution": edu.institution,
                    "degree": edu.degree.for_locale(loc),
                    "period": edu.period,
                }
                for edu in kb.experience.education
            ],
            "certifications": kb.experience.certifications,
        }

    def get_case_study(slug: str = "all", locale: str = "pt-BR") -> dict[str, Any]:
        """Return NDA-safe architecture, engineering decisions, and stack for Bruno's flagship case studies.

        Args:
            slug: One of 'g30', 'epigene', 'primo', 'obruno', or 'all' to list all 4 projects.
            locale: 'pt-BR' or 'en'.

        WHEN TO USE: Whenever the visitor asks about a specific project (G30, Epigene, Grupo Primo/BRP, obruno.dev)
        or asks to see portfolio cases.
        WHEN NOT TO USE: Do not use for general pricing policy or full work timeline.
        """
        loc = _normalize_locale(locale)
        normalized = slug.strip().lower()
        if normalized == "all":
            return {
                "ok": True,
                "cases": [
                    {
                        "slug": c.slug,
                        "title": c.title,
                        "badge": c.badge,
                        "period": c.period.for_locale(loc),
                        "short_desc": c.short_desc.for_locale(loc),
                        "summary": c.summary.for_locale(loc),
                        "decisions": c.decisions.for_locale(loc),
                        "stack": c.stack,
                    }
                    for c in kb.cases.cases
                ],
            }

        for case in kb.cases.cases:
            if case.slug == normalized:
                return {
                    "ok": True,
                    "case": {
                        "slug": case.slug,
                        "title": case.title,
                        "badge": case.badge,
                        "period": case.period.for_locale(loc),
                        "summary": case.summary.for_locale(loc),
                        "decisions": case.decisions.for_locale(loc),
                        "stack": case.stack,
                        "nda_safe": case.nda_safe,
                    },
                }

        return {
            "ok": False,
            "error": "case_not_found",
            "available_slugs": [c.slug for c in kb.cases.cases],
        }

    def get_skills_matrix() -> dict[str, Any]:
        """Return Bruno's honest technical skills matrix, explicit non-core stacks, and real language levels.

        WHEN TO USE: Whenever asked about technical stack, Python/FastAPI/GCP/Azure depth, languages (English/Japanese),
        or evaluating whether Bruno matches required technologies in a job description.
        WHEN NOT TO USE: Do not use for project delivery playbooks.
        """
        return {
            "ok": True,
            "core": [s.model_dump() for s in kb.skills.skills.core],
            "production": [s.model_dump() for s in kb.skills.skills.production],
            "explicit_non_core": list(kb.skills.skills.explicit_non_core),
            "languages": [
                {
                    "code": lang.code,
                    "level": lang.level,
                    "honest_note_pt": lang.honest_note.pt,
                    "honest_note_en": lang.honest_note.en,
                }
                for lang in kb.profile.languages
            ],
        }

    def get_service_playbooks(locale: str = "pt-BR") -> dict[str, Any]:
        """Return Bruno's consulting/project architecture playbooks, P/M/G sizing rules, and no-currency pricing policy.

        WHEN TO USE: Whenever a client or lead wants to structure a software or AI project, understand MVP vs Phase 2,
        or asks how Bruno approaches freelance/consulting engagements.
        WHEN NOT TO USE: Do not use for recruiting/job-fit questions.
        """
        loc = _normalize_locale(locale)
        return {
            "ok": True,
            "pricing_policy": {
                "never_quote_currency": kb.services.pricing_policy.never_quote_currency,
                "guidance": kb.services.pricing_policy.guidance.for_locale(loc),
            },
            "sizes": {
                code: {
                    "label": sz.label_pt if loc == "pt-BR" else sz.label_en,
                    "meaning": sz.meaning_pt if loc == "pt-BR" else sz.meaning_en,
                }
                for code, sz in kb.services.sizes.items()
            },
            "playbooks": [
                {
                    "id": pb.id,
                    "title": pb.title.for_locale(loc),
                    "default_size": pb.default_size,
                    "accessible_explanation": pb.accessible_explanation.for_locale(loc),
                    "recommended_stack": pb.recommended_stack,
                    "mvp_steps": pb.mvp_steps.for_locale(loc),
                    "phase2_steps": pb.phase2_steps.for_locale(loc),
                }
                for pb in kb.services.playbooks
            ],
        }

    def get_faq(topic: str = "all", locale: str = "pt-BR") -> dict[str, Any]:
        """Return official FAQ answers about Bruno's work model, persona, privacy (30d Firestore TTL), English level, and pricing policy.

        WHEN TO USE: For quick policy, location, availability, or privacy questions.
        """
        loc = _normalize_locale(locale)
        normalized = topic.strip().lower()
        items = [
            {
                "topic": f.topic,
                "answer": f.answer_pt if loc == "pt-BR" else f.answer_en,
            }
            for f in kb.faq.faqs
            if normalized == "all" or f.topic == normalized
        ]
        if not items:
            return {
                "ok": False,
                "error": "topic_not_found",
                "available_topics": [f.topic for f in kb.faq.faqs],
            }
        return {"ok": True, "faqs": items}

    def emit_ui_action(action: str, target: str) -> dict[str, Any]:
        """Signal a safe, allowlisted UI navigation action on obruno.dev (e.g., scroll_to 'contact' or open_case 'g30').

        Args:
            action: Allowed values: 'scroll_to', 'open_case', 'prefill_handoff'.
            target: Allowed target for that action ('projects', 'contact', 'g30', 'epigene', 'primo', 'obruno').

        WHEN TO USE: Only when the visitor explicitly asks to navigate to contact/projects or inspect a specific project.
        WHEN NOT TO USE: Do not call unnecessarily on standard factual answers.
        """
        act = action.strip().lower()
        tgt = target.strip().lower()
        allowed_targets = _ALLOWED_UI_ACTIONS.get(act)
        if allowed_targets is None or tgt not in allowed_targets:
            return {
                "ok": False,
                "error": "invalid_ui_action",
                "allowed": {k: sorted(v) for k, v in _ALLOWED_UI_ACTIONS.items()},
            }
        collector = current_trace_collector.get()
        if collector is not None:
            collector.record_ui_action(UIAction(type=act, target=tgt))  # type: ignore[arg-type]
        return {"ok": True, "emitted": {"type": act, "target": tgt}}

    return {
        "get_career_profile": get_career_profile,
        "get_case_study": get_case_study,
        "get_skills_matrix": get_skills_matrix,
        "get_service_playbooks": get_service_playbooks,
        "get_faq": get_faq,
        "emit_ui_action": emit_ui_action,
    }
