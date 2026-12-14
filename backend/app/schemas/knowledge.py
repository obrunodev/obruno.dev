from typing import Literal

from pydantic import BaseModel, Field


class BilingualText(BaseModel):
    pt: str = Field(min_length=1)
    en: str = Field(min_length=1)

    def for_locale(self, locale: Literal["pt-BR", "en"]) -> str:
        return self.pt if locale == "pt-BR" else self.en


class BilingualList(BaseModel):
    pt: list[str] = Field(min_length=1)
    en: list[str] = Field(min_length=1)

    def for_locale(self, locale: Literal["pt-BR", "en"]) -> list[str]:
        return self.pt if locale == "pt-BR" else self.en


class CurrentRole(BaseModel):
    company: str = Field(min_length=1)
    title: BilingualText
    since: str = Field(min_length=4)


class Availability(BaseModel):
    open_to_roles: BilingualText
    open_to_projects: BilingualText


class PublicContact(BaseModel):
    email: str = Field(min_length=3)
    whatsapp_number: str = Field(min_length=8)
    whatsapp_url: str = Field(min_length=10)
    linkedin: str = Field(min_length=10)
    github: str = Field(min_length=10)


class LanguageSkill(BaseModel):
    code: str = Field(min_length=2)
    name: BilingualText
    level: Literal["native", "fluent", "intermediate", "elementary"]
    honest_note: BilingualText


class ProfileKnowledge(BaseModel):
    name: str = Field(min_length=1)
    handle: str = Field(min_length=1)
    location: BilingualText
    headline: BilingualText
    summary: BilingualText
    years_experience: int = Field(ge=1)
    current_role: CurrentRole
    availability: Availability
    contact: PublicContact
    languages: list[LanguageSkill] = Field(min_length=1)


class ExperienceEntry(BaseModel):
    id: str = Field(min_length=1)
    company: str = Field(min_length=1)
    role: BilingualText
    period: BilingualText
    location: str = Field(min_length=1)
    highlights: BilingualList
    stack: list[str] = Field(min_length=1)


class EducationEntry(BaseModel):
    institution: str = Field(min_length=1)
    degree: BilingualText
    period: str = Field(min_length=4)


class ExperienceKnowledge(BaseModel):
    experiences: list[ExperienceEntry] = Field(min_length=1)
    education: list[EducationEntry] = Field(min_length=1)
    certifications: list[str] = Field(default_factory=list)


class CaseStudy(BaseModel):
    slug: str = Field(min_length=1)
    title: str = Field(min_length=1)
    badge: str = Field(min_length=1)
    short_desc: BilingualText
    period: BilingualText
    summary: BilingualText
    decisions: BilingualList
    stack: list[str] = Field(min_length=1)
    nda_safe: bool = True


class CasesKnowledge(BaseModel):
    cases: list[CaseStudy] = Field(min_length=1)


class SkillItem(BaseModel):
    name: str = Field(min_length=1)
    level: Literal["expert", "production", "working", "elementary"]
    years: int | None = None
    proof: str = Field(min_length=1)


class SkillsGroups(BaseModel):
    core: list[SkillItem] = Field(min_length=1)
    production: list[SkillItem] = Field(min_length=1)
    explicit_non_core: list[str] = Field(min_length=1)


class SkillsKnowledge(BaseModel):
    skills: SkillsGroups


class PricingPolicy(BaseModel):
    never_quote_currency: bool = True
    guidance: BilingualText


class SizeDefinition(BaseModel):
    label_pt: str = Field(min_length=1)
    label_en: str = Field(min_length=1)
    meaning_pt: str = Field(min_length=1)
    meaning_en: str = Field(min_length=1)


class ServicePlaybook(BaseModel):
    id: str = Field(min_length=1)
    title: BilingualText
    default_size: Literal["P", "M", "G"]
    accessible_explanation: BilingualText
    recommended_stack: list[str] = Field(min_length=1)
    mvp_steps: BilingualList
    phase2_steps: BilingualList


class ServicesKnowledge(BaseModel):
    pricing_policy: PricingPolicy
    sizes: dict[Literal["P", "M", "G"], SizeDefinition]
    playbooks: list[ServicePlaybook] = Field(min_length=1)


class FaqItem(BaseModel):
    topic: str = Field(min_length=1)
    question_pt: str = Field(min_length=1)
    answer_pt: str = Field(min_length=1)
    answer_en: str = Field(min_length=1)


class FaqKnowledge(BaseModel):
    faqs: list[FaqItem] = Field(min_length=1)


class KnowledgeBase(BaseModel):
    profile: ProfileKnowledge
    experience: ExperienceKnowledge
    cases: CasesKnowledge
    skills: SkillsKnowledge
    services: ServicesKnowledge
    faq: FaqKnowledge
