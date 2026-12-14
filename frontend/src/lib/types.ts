export type Locale = "pt-BR" | "en";
export type Theme = "light" | "dark";
export type FlowNodeKind = "input" | "guardrail" | "agent" | "sub_agent" | "tool" | "llm" | "output";
export type FlowNodeStatus = "pending" | "running" | "done" | "blocked" | "error";
export type CardTier = "ok" | "warn" | "err" | "inv";
export type AgentMode = "chat" | "job_fit" | "project_blueprint";

export interface TokenUsage {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
}

export interface PromptSnapshot {
  system: string;
  user: string;
  tools_and_context: string;
}

export interface FlowNode {
  node_id: string;
  parent_id: string | null;
  kind: FlowNodeKind;
  type_label: string;
  name: string;
  sub: string;
  status: FlowNodeStatus;
  latency_ms: number;
  tokens?: TokenUsage | null;
  has_prompt: boolean;
  prompt_preview?: PromptSnapshot | null;
  tool_io?: Record<string, unknown> | null;
}

export interface ExecutionFlow {
  agent_name: string;
  model_name: string;
  total_latency_ms: number;
  tokens: TokenUsage;
  blocked: boolean;
  nodes: FlowNode[];
  prompt: PromptSnapshot;
}

export interface MessageCard {
  kind: "job_fit" | "project_blueprint" | "experience" | "skills" | "case_study";
  title: string;
  badge: string;
  badge_tier: CardTier;
  left_title: string;
  left_tier: CardTier;
  left_items: string[];
  right_title: string;
  right_tier: CardTier;
  right_items: string[];
  handoff_summary?: string | null;
  share_payload?: Record<string, unknown> | null;
}

export interface UIAction {
  type: "scroll_to" | "open_case" | "switch_studio_tab" | "prefill_handoff";
  target: string;
  payload?: Record<string, unknown> | null;
}

export interface ChatMessage {
  message_id: string;
  role: "user" | "assistant";
  text: string;
  created_at: string;
  blocked?: boolean;
  isError?: boolean;
  errorCode?: string;
  streaming?: boolean;
  statusLabel?: string;
  card?: MessageCard | null;
  flow?: ExecutionFlow | null;
  ui_actions?: UIAction[];
  presets?: QuickPreset[];
}

export interface QuickPreset {
  id: string;
  label: string;
  mode: AgentMode;
  prompt: string;
  refinement?: string;
}

export interface SessionSummary {
  session_id: string;
  title: string;
  mode: AgentMode;
  locale: Locale;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface SessionDetail {
  session_id: string;
  title: string;
  mode: AgentMode;
  locale: Locale;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
  latest_handoff?: string | null;
}

export interface ShareRecord {
  share_token: string;
  kind: "job_fit" | "project_blueprint";
  locale: Locale;
  card: MessageCard;
  summary_text: string;
  created_at: string;
  expires_at: string;
}

export interface LeadCreateInput {
  name: string;
  contact: string;
  contact_channel: "email" | "whatsapp" | "other";
  message: string;
  context_type: "job_fit" | "project" | "general";
  context_summary?: string;
  client_request_id: string;
}
