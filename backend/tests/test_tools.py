from pathlib import Path

from app.agents.telemetry_context import RunTraceCollector, current_trace_collector
from app.agents.tools import build_portfolio_tools
from app.knowledge_loader import load_knowledge_base

REAL_KB_DIR = Path(__file__).resolve().parent.parent / "knowledge"


def test_career_profile_tool_bilingual() -> None:
    kb = load_knowledge_base(REAL_KB_DIR)
    tools = build_portfolio_tools(kb)

    pt_res = tools["get_career_profile"](locale="pt-BR")
    en_res = tools["get_career_profile"](locale="en")

    assert pt_res["ok"] is True
    assert en_res["ok"] is True
    assert pt_res["profile"]["name"] == "Bruno R. Pianca"
    assert len(pt_res["experiences"]) >= 6
    assert any("Epigene" in e["company"] for e in en_res["experiences"])


def test_case_study_tool_valid_and_invalid_slug() -> None:
    kb = load_knowledge_base(REAL_KB_DIR)
    tools = build_portfolio_tools(kb)

    all_cases = tools["get_case_study"](slug="all", locale="en")
    assert all_cases["ok"] is True
    assert len(all_cases["cases"]) == 4

    g30 = tools["get_case_study"](slug="g30", locale="pt-BR")
    assert g30["ok"] is True
    assert g30["case"]["slug"] == "g30"

    missing = tools["get_case_study"](slug="nonexistent", locale="pt-BR")
    assert missing["ok"] is False
    assert missing["error"] == "case_not_found"
    assert "g30" in missing["available_slugs"]


def test_skills_playbooks_and_faq_tools() -> None:
    kb = load_knowledge_base(REAL_KB_DIR)
    tools = build_portfolio_tools(kb)

    skills = tools["get_skills_matrix"]()
    assert skills["ok"] is True
    assert any("Java" in item for item in skills["explicit_non_core"])

    playbooks = tools["get_service_playbooks"](locale="en")
    assert playbooks["ok"] is True
    assert playbooks["pricing_policy"]["never_quote_currency"] is True
    assert len(playbooks["playbooks"]) >= 3

    faq_ok = tools["get_faq"](topic="english", locale="pt-BR")
    assert faq_ok["ok"] is True
    assert len(faq_ok["faqs"]) == 1

    faq_err = tools["get_faq"](topic="unknown_topic", locale="pt-BR")
    assert faq_err["ok"] is False
    assert faq_err["error"] == "topic_not_found"


def test_emit_ui_action_allowlist_and_recording() -> None:
    kb = load_knowledge_base(REAL_KB_DIR)
    tools = build_portfolio_tools(kb)

    collector = RunTraceCollector(
        message_id="a_1",
        session_id="s_1",
        locale="pt-BR",
        max_chars=1000,
        agent_name="ConciergeRootAgent",
        model_name="gemini-2.5-flash",
        user_input="Quero entrar em contato",
    )
    tok = current_trace_collector.set(collector)
    try:
        ok_res = tools["emit_ui_action"](action="scroll_to", target="contact")
        assert ok_res["ok"] is True
        assert len(collector.ui_actions) == 1
        assert collector.ui_actions[0].target == "contact"

        bad_res = tools["emit_ui_action"](action="eval_js", target="alert(1)")
        assert bad_res["ok"] is False
        assert bad_res["error"] == "invalid_ui_action"
    finally:
        current_trace_collector.reset(tok)
