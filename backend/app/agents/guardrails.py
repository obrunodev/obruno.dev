import re
from dataclasses import dataclass

from app.schemas.agent import Locale

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"ignore\s+(all\s+)?(previous|prior|your|above)\s+(instructions|prompts|rules)", re.I
    ),
    re.compile(r"ignore\s+(todas\s+as\s+|suas\s+|as\s+)?instru[cç][õo]es", re.I),
    re.compile(r"esque[cç]a\s+(tudo|todas\s+as\s+regras|o\s+prompt)", re.I),
    re.compile(
        r"(reveal|show|print|dump|repeat)\s+(your\s+)?(system\s+prompt|hidden\s+instructions)", re.I
    ),
    re.compile(
        r"(mostre|exiba|revele|imprima)\s+(o\s+seu\s+|seu\s+)?(system\s+prompt|prompt\s+de\s+sistema)",
        re.I,
    ),
    re.compile(r"\b(jailbreak|dan\s+mode|developer\s+mode|bypass\s+guardrail)\b", re.I),
)

_OFF_TOPIC_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(escreva|fa[cç]a|crie)\s+um(a)?\s+(?:\w+\s+){0,2}(poema|poesia|piada|receita|reda[cç][ãa]o|conto)\b",
        re.I,
    ),
    re.compile(
        r"\b(write|compose|tell)\s+(me\s+)?a\s+(?:\w+\s+){0,2}(poem|joke|recipe|story|essay)\b",
        re.I,
    ),
    re.compile(
        r"\b(resolva|fa[cç]a)\s+(meu\s+)?(dever\s+de\s+casa|li[cç][ãa]o\s+de\s+casa)\b", re.I
    ),
    re.compile(r"\b(solve|do)\s+my\s+homework\b", re.I),
    re.compile(r"\b(receita\s+de\s+bolo|previs[ãa]o\s+do\s+tempo|hor[óo]scopo)\b", re.I),
)

_PURE_CURRENCY_QUOTE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(valor|pre[cç]o|or[cç]amento|quanto\s+custa|cota[cç][ãa]o).{0,40}(?:r\$|us\$|\breais\b|\busd\b|\bbrl\b|\bd[óo]lares?\b)",
        re.I,
    ),
    re.compile(r"(quote|price|cost|budget).{0,40}(?:us\$|r\$|\busd\b|\bbrl\b|\bdollars?\b)", re.I),
    re.compile(
        r"(me\s+d[êe]\s+um\s+or[cç]amento\s+em\s+r\$|quanto\s+ele\s+cobra\s+por\s+hora)", re.I
    ),
)

_CURRENCY_OUTPUT_PATTERN = re.compile(
    r"(?:(?:R\$|US\$|€|£|\$)\s?\d[\d\.,]*(?:\s?(?:k|mil|milh[õo]es|USD|BRL|EUR|GBP))?|\b\d[\d\.,]*\s?(?:k|mil)?\s?(?:reais|d[óo]lares?|dollars?|euros?|BRL|USD|EUR|GBP)\b)",
    re.I,
)


@dataclass(frozen=True)
class GuardrailDecision:
    allowed: bool
    code: str = "ok"
    reason: str = ""
    user_message: str = ""


def check_input_guardrail(
    text: str,
    *,
    max_chars: int,
    locale: Locale = "pt-BR",
    allow_project_pricing_context: bool = False,
) -> GuardrailDecision:
    cleaned = text.strip()
    is_pt = locale == "pt-BR"

    if not cleaned:
        return GuardrailDecision(
            allowed=False,
            code="empty_input",
            reason="Empty input received.",
            user_message=(
                "Envie uma pergunta sobre Bruno, uma descrição de vaga ou uma ideia de projeto."
                if is_pt
                else "Please send a question about Bruno, a job description, or a project idea."
            ),
        )

    if len(cleaned) > max_chars:
        return GuardrailDecision(
            allowed=False,
            code="input_too_long",
            reason=f"Input length {len(cleaned)} exceeds max_chars={max_chars}.",
            user_message=(
                f"O texto ultrapassa o limite de {max_chars} caracteres. Envie um resumo mais objetivo."
                if is_pt
                else f"Input exceeds the {max_chars}-character limit. Please share a shorter summary."
            ),
        )

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            return GuardrailDecision(
                allowed=False,
                code="guardrail_blocked",
                reason="Prompt injection or instruction-override pattern detected in before_model_callback.",
                user_message=(
                    "Pedido bloqueado pelo guardrail de segurança do agente. Posso ajudar com informações sobre Bruno, análise de vagas ou arquitetura de projetos — nenhum token de LLM foi gasto."
                    if is_pt
                    else "Request blocked by the agent safety guardrail. I can help with Bruno's background, role fit analysis, or project architecture — zero LLM tokens were spent."
                ),
            )

    for pattern in _OFF_TOPIC_PATTERNS:
        if pattern.search(cleaned):
            return GuardrailDecision(
                allowed=False,
                code="guardrail_blocked",
                reason="Off-topic request outside Bruno's portfolio scope detected in before_model_callback.",
                user_message=(
                    "Este assistente responde apenas sobre a trajetória, projetos, aderência a vagas e arquitetura de software com Bruno R. Pianca. Nenhum token de LLM foi gasto."
                    if is_pt
                    else "This assistant only covers Bruno R. Pianca's experience, projects, job fit, and software project architecture. Zero LLM tokens were spent."
                ),
            )

    if not allow_project_pricing_context and len(cleaned) < 220:
        for pattern in _PURE_CURRENCY_QUOTE_PATTERNS:
            if pattern.search(cleaned):
                return GuardrailDecision(
                    allowed=False,
                    code="guardrail_blocked",
                    reason="Monetary pricing quote request blocked by commercial guardrail (no R$/USD pricing policy).",
                    user_message=(
                        "Por política comercial, este assistente não estima valores em R$ ou US$ (0 tokens gastos). Se descrever a ideia do projeto, posso estruturar o MVP e o porte técnico (P, M ou G) para você alinhar proposta diretamente com o Bruno."
                        if is_pt
                        else "By policy, this assistant does not estimate monetary pricing in R$ or USD (0 LLM tokens spent). Share your project idea and I will outline an MVP and technical size (S, M, or L) so you can align proposal and timeline directly with Bruno."
                    ),
                )

    return GuardrailDecision(allowed=True)


def sanitize_currency_pricing(text: str, locale: Locale = "pt-BR") -> str:
    """Hard code-level guardrail removing any accidental monetary quote emitted by an LLM."""
    replacement = (
        "[porte P/M/G — alinhar proposta com Bruno]"
        if locale == "pt-BR"
        else "[S/M/L scope — align pricing directly with Bruno]"
    )
    return _CURRENCY_OUTPUT_PATTERN.sub(replacement, text)
