import type { Locale, QuickPreset } from "./types";

export interface ProjectSummaryItem {
  slug: "g30" | "epigene" | "primo" | "obruno";
  name: string;
  desc: Record<Locale, string>;
  prompt: Record<Locale, string>;
}

export const PROJECTS: ProjectSummaryItem[] = [
  {
    slug: "g30",
    name: "G30 Inteligência Automotiva",
    desc: {
      "pt-BR": "FastAPI assíncrono, Cosmos DB e agente único com tool calling.",
      en: "Async FastAPI, Cosmos DB, and single-agent tool calling.",
    },
    prompt: {
      "pt-BR": "Explique o case da G30 Inteligência Automotiva: arquitetura em FastAPI assíncrono, Cosmos DB e otimização do agente com tool calling.",
      en: "Explain the G30 Inteligência Automotiva case study: async FastAPI, Cosmos DB, and single-agent tool calling optimization.",
    },
  },
  {
    slug: "epigene",
    name: "Epigene DNA Experts",
    desc: {
      "pt-BR": "Tech Lead em HealthTech no GCP com DNA, wearables e LLMs.",
      en: "HealthTech Tech Lead on GCP with DNA, wearables, and LLMs.",
    },
    prompt: {
      "pt-BR": "Conte sobre a atuação do Bruno como Tech Lead na Epigene DNA Experts no GCP com exames de DNA, wearables e LLMs.",
      en: "Tell me about Bruno's work as Tech Lead at Epigene DNA Experts on GCP with DNA exams, wearables, and LLMs.",
    },
  },
  {
    slug: "primo",
    name: "Grupo Primo · BRP",
    desc: {
      "pt-BR": "EdTech em escala e integrações de e-commerce, ERPs e CRMs.",
      en: "High-scale EdTech and e-commerce, ERP, and CRM integrations.",
    },
    prompt: {
      "pt-BR": "Detalhe o case do Grupo Primo / BRP Soluções com EdTech em escala e integrações de e-commerce, ERPs e CRMs.",
      en: "Detail the Grupo Primo / BRP Soluções case study with high-scale EdTech and e-commerce, ERP, and CRM integrations.",
    },
  },
  {
    slug: "obruno",
    name: "obruno.dev",
    desc: {
      "pt-BR": "Este site: agente construído com Google ADK, Vertex AI e Cloud Run.",
      en: "This site: agent built with Google ADK, Vertex AI, and Cloud Run.",
    },
    prompt: {
      "pt-BR": "Como funciona a arquitetura deste próprio site obruno.dev no GCP com Google ADK, Vertex AI, Cloud Run e Firestore?",
      en: "How is this obruno.dev site architected on GCP with Google ADK, Vertex AI, Cloud Run, and Firestore?",
    },
  },
];

export const JOB_FIT_PRESETS: Record<Locale, QuickPreset[]> = {
  "pt-BR": [
    {
      id: "job_python",
      label: "Sênior Python + IA",
      mode: "job_fit",
      prompt:
        "Vaga: Desenvolvedor Backend Sênior Python + IA. Requisitos: 5+ anos com Python, FastAPI assíncrono, bancos SQL/NoSQL, Docker, cloud (GCP ou Azure) e construção de agentes de IA com tool calling em produção. Trabalho remoto no Brasil.",
    },
    {
      id: "job_lead",
      label: "Tech Lead GCP",
      mode: "job_fit",
      prompt:
        "Vaga: Tech Lead Backend hands-on em GCP. Requisitos: liderança técnica de squad enxuta, arquitetura de serviços Python em Cloud Run, observabilidade, automação de deploys HML/PRD e integrações com LLMs (Gemini/OpenAI).",
    },
    {
      id: "job_java_gap",
      label: "Java + Inglês C2 (gap honesto)",
      mode: "job_fit",
      prompt:
        "Vaga: Senior Full Stack Engineer (Java 21 + Spring Boot + Angular). Requisito eliminatório: inglês falado fluente (C2) para dailies e alinhamentos diários em inglês com stakeholders nos EUA e 5+ anos comerciais em Java Spring.",
    },
  ],
  en: [
    {
      id: "job_python",
      label: "Senior Python + AI",
      mode: "job_fit",
      prompt:
        "Role: Senior Backend Engineer (Python + AI). Requirements: 5+ years in Python, async FastAPI, SQL/NoSQL databases, Docker, GCP or Azure, and production tool-calling AI agents. Remote Brazil.",
    },
    {
      id: "job_lead",
      label: "GCP Tech Lead",
      mode: "job_fit",
      prompt:
        "Role: Hands-on GCP Tech Lead. Requirements: leading a lean backend squad, Python services on Cloud Run, observability, staging/prod CI/CD automation, and LLM integrations (Gemini/OpenAI).",
    },
    {
      id: "job_java_gap",
      label: "Java + C2 English (honest gap)",
      mode: "job_fit",
      prompt:
        "Role: Senior Full Stack Engineer (Java 21 + Spring Boot + Angular). Mandatory eliminatory requirement: fluent C2 spoken English for daily calls with US stakeholders and 5+ commercial years in Java Spring.",
    },
  ],
};

export const PROJECT_PRESETS: Record<Locale, QuickPreset[]> = {
  "pt-BR": [
    {
      id: "proj_wpp",
      label: "WhatsApp IA + ERP",
      mode: "project_blueprint",
      prompt:
        "Quero criar um assistente de atendimento comercial no WhatsApp com IA que tire dúvidas de clientes, consulte estoque e status de pedidos no nosso ERP e passe o atendimento pronto para um vendedor humano.",
    },
    {
      id: "proj_health",
      label: "Saúde & Wearables",
      mode: "project_blueprint",
      prompt:
        "Queremos uma plataforma de acompanhamento de saúde no GCP que integre dados de Apple Health e Oura Ring com exames laboratoriais e gere resumos claros para médicos revisarem.",
    },
    {
      id: "proj_refine",
      label: "Refinar: começar sem ERP",
      mode: "project_blueprint",
      prompt:
        "Assistente de atendimento comercial no WhatsApp com IA integrado ao ERP para consulta de pedidos e handoff humano.",
      refinement:
        "Quero começar bem menor na Fase 1, sem integrar com o ERP ainda — apenas triagem no WhatsApp e resumo para o vendedor humano.",
    },
  ],
  en: [
    {
      id: "proj_wpp",
      label: "AI WhatsApp + ERP",
      mode: "project_blueprint",
      prompt:
        "I want an AI sales assistant on WhatsApp that answers customer questions, checks live inventory and order status in our ERP, and hands off a clean summary to a human sales rep.",
    },
    {
      id: "proj_health",
      label: "Health & Wearables",
      mode: "project_blueprint",
      prompt:
        "We want a health tracking platform on GCP integrating Apple Health and Oura Ring data with lab exams to produce clear AI-assisted summaries for clinicians.",
    },
    {
      id: "proj_refine",
      label: "Refine: start without ERP",
      mode: "project_blueprint",
      prompt:
        "AI sales assistant on WhatsApp integrated with an ERP for order lookups and human sales handoff.",
      refinement:
        "Let's make Phase 1 much leaner by dropping the ERP integration for now — focus strictly on WhatsApp triage and structured handoff to human reps.",
    },
  ],
};

export const DICTIONARY = {
  "pt-BR": {
    nav: {
      projects: "Projetos",
      contact: "Contato",
      toDark: "Ativar modo escuro",
      toLight: "Ativar modo claro",
    },
    hero: {
      h1: "Backend, cloud e agentes de IA.",
      sub: "Python, FastAPI, GCP e Google ADK.",
      cta: "Abrir agente",
      projects: "Projetos ↓",
    },
    projects: { title: "Projetos" },
    contact: {
      title: "Contato",
      name: "Nome",
      namePh: "Seu nome",
      channel: "E-mail ou WhatsApp",
      channelPh: "voce@empresa.com ou +55 ...",
      msg: "Mensagem",
      msgPh: "Conte brevemente sobre a vaga ou projeto...",
      send: "Enviar",
      sending: "Enviando...",
      sent: "Mensagem enviada.",
      invalid: "Preencha nome e contato.",
      error: "Não foi possível enviar agora. Tente pelo WhatsApp ou e-mail.",
    },
    mascot: { tip: "Perguntar ao agente", aria: "Abrir agente de IA" },
    modal: {
      title: "Assistente · obruno.dev",
      mobileTitle: "Assistente",
      sub: "Google ADK · Vertex AI",
      greet: "Como posso ajudar?",
      opts: [
        { id: "job", label: "Analisar uma vaga" },
        { id: "project", label: "Estruturar um projeto" },
        { id: "exp", label: "Experiências" },
        { id: "stack", label: "Stack técnica" },
        { id: "cases", label: "Cases" },
      ],
      jobPromptHint:
        "Cole a descrição da vaga no campo abaixo ou escolha um cenário pronto para testar a análise real com o JobFitAgent:",
      projectPromptHint:
        "Descreva sua ideia de projeto abaixo ou escolha um exemplo para gerar um blueprint de MVP e porte técnico (P / M / G, sem valores em R$):",
      placeholder: "Pergunte sobre Bruno, vaga ou projeto...",
      jobPlaceholder: "Cole a descrição da vaga...",
      projectPlaceholder: "Descreva a ideia do projeto...",
      modeChipJob: "Modo: JobFitAgent",
      modeChipProject: "Modo: ProjectArchitectAgent",
      clearMode: "Voltar ao chat livre",
      history: "Histórico",
      newChat: "Nova",
      close: "Fechar",
      tabChat: "Chat",
      tabFlow: "Fluxo ADK",
      tabAria: "Alternar entre Chat e Fluxo ADK",
      sendAria: "Enviar mensagem",
      flowTitle: "Fluxo Google ADK",
      flowEmpty: "Envie uma mensagem para acompanhar o fluxo ao vivo.",
      viewFlow: "ver fluxo",
      viewPrompt: "Ver prompt",
      hidePrompt: "Ocultar prompt",
      viewToolIo: "Ver I/O",
      hideToolIo: "Ocultar I/O",
      steps: "etapas",
      activeMsg: "Mensagem selecionada:",
      sysPrompt: "System Prompt",
      userPrompt: "User Prompt",
      toolCtx: "Tools & Contexto",
      histTitle: "Histórico (Firestore · 30d)",
      histEmpty: "Nenhuma conversa salva neste dispositivo.",
      histLoading: "Carregando histórico...",
      histClear: "Limpar histórico",
      histConfirm: "Apagar todas as conversas salvas neste dispositivo?",
      histYes: "Apagar tudo",
      histNo: "Cancelar",
      histCleared: "Histórico apagado.",
      err429Title: "Limite temporário atingido (429)",
      err429Desc: "Aguarde alguns minutos ou fale direto pelo Contato. Seu texto foi mantido.",
      errGenericTitle: "Falha temporária no agente",
      errGenericDesc: "Tente novamente em instantes ou leve a conversa para o Contato.",
      retry: "Tentar novamente",
      guardTitle: "Bloqueado pelo Guardrail ADK",
      guardDesc:
        "Pedido bloqueado em before_model_callback. Nenhum token de LLM foi gasto.",
      useContact: "Levar para Contato",
      share: "Compartilhar (30d)",
      shareCopied: "Link compartilhável copiado!",
      copy: "Copiar",
      copied: "Copiado!",
      thinking: "Executando Google ADK...",
    },
  },
  en: {
    nav: {
      projects: "Projects",
      contact: "Contact",
      toDark: "Enable dark mode",
      toLight: "Enable light mode",
    },
    hero: {
      h1: "Backend, cloud, and AI agents.",
      sub: "Python, FastAPI, GCP, and Google ADK.",
      cta: "Open agent",
      projects: "Projects ↓",
    },
    projects: { title: "Projects" },
    contact: {
      title: "Contact",
      name: "Name",
      namePh: "Your name",
      channel: "Email or WhatsApp",
      channelPh: "you@company.com or +55 ...",
      msg: "Message",
      msgPh: "Share a brief note about the role or project...",
      send: "Send",
      sending: "Sending...",
      sent: "Message sent.",
      invalid: "Enter name and contact.",
      error: "Could not send right now. Reach out via WhatsApp or email.",
    },
    mascot: { tip: "Ask the agent", aria: "Open AI agent" },
    modal: {
      title: "Assistant · obruno.dev",
      mobileTitle: "Assistant",
      sub: "Google ADK · Vertex AI",
      greet: "How can I help?",
      opts: [
        { id: "job", label: "Analyze a role" },
        { id: "project", label: "Architect a project" },
        { id: "exp", label: "Experience" },
        { id: "stack", label: "Tech stack" },
        { id: "cases", label: "Cases" },
      ],
      jobPromptHint:
        "Paste a job description below or pick a preset scenario to run a live analysis with JobFitAgent:",
      projectPromptHint:
        "Describe your project idea below or choose an example to generate an MVP blueprint and technical size (S / M / L, no currency quotes):",
      placeholder: "Ask about Bruno, a role, or a project...",
      jobPlaceholder: "Paste the job description...",
      projectPlaceholder: "Describe your project idea...",
      modeChipJob: "Mode: JobFitAgent",
      modeChipProject: "Mode: ProjectArchitectAgent",
      clearMode: "Back to free chat",
      history: "History",
      newChat: "New",
      close: "Close",
      tabChat: "Chat",
      tabFlow: "ADK Flow",
      tabAria: "Switch between Chat and ADK Flow",
      sendAria: "Send message",
      flowTitle: "Google ADK Flow",
      flowEmpty: "Send a message to inspect the live execution flow.",
      viewFlow: "view flow",
      viewPrompt: "View prompt",
      hidePrompt: "Hide prompt",
      viewToolIo: "View I/O",
      hideToolIo: "Hide I/O",
      steps: "steps",
      activeMsg: "Selected message:",
      sysPrompt: "System Prompt",
      userPrompt: "User Prompt",
      toolCtx: "Tools & Context",
      histTitle: "History (Firestore · 30d)",
      histEmpty: "No saved conversations on this device.",
      histLoading: "Loading history...",
      histClear: "Clear history",
      histConfirm: "Delete all saved conversations from this device?",
      histYes: "Delete all",
      histNo: "Cancel",
      histCleared: "History cleared.",
      err429Title: "Rate limit reached (429)",
      err429Desc: "Wait a few minutes or reach out via Contact. Your typed text was kept.",
      errGenericTitle: "Temporary agent error",
      errGenericDesc: "Please retry in a moment or move the conversation to Contact.",
      retry: "Try again",
      guardTitle: "Blocked by ADK Guardrail",
      guardDesc: "Request halted in before_model_callback. Zero LLM tokens spent.",
      useContact: "Go to Contact",
      share: "Share link (30d)",
      shareCopied: "Shareable link copied!",
      copy: "Copy",
      copied: "Copied!",
      thinking: "Running Google ADK...",
    },
  },
} as const;
