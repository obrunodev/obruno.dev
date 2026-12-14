"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  ApiHttpError,
  clearAllSessions,
  getSessionDetail,
  listSessions,
  streamAgentTurn,
} from "@/lib/api-client";
import {
  DICTIONARY,
  JOB_FIT_PRESETS,
  PROJECT_PRESETS,
  type ProjectSummaryItem,
} from "@/lib/i18n";
import type {
  AgentMode,
  ChatMessage,
  ExecutionFlow,
  FlowNode,
  Locale,
  MessageCard,
  QuickPreset,
  SessionSummary,
  TokenUsage,
  UIAction,
} from "@/lib/types";
import { AdkFlowchart } from "./AdkFlowchart";
import { FormattedMessageText } from "./FormattedMessageText";
import { MessageCardView } from "./MessageCardView";

interface AgentModalProps {
  open: boolean;
  locale: Locale;
  initialProject: ProjectSummaryItem | null;
  onClose: () => void;
  onHandoff: (summary: string, kind: "job_fit" | "project" | "general", navigate?: boolean) => void;
  onNavigateSection: (target: string) => void;
  onToast: (msg: string) => void;
}

function makeTempId(prefix: string): string {
  return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
}

export function AgentModal({
  open,
  locale,
  initialProject,
  onClose,
  onHandoff,
  onNavigateSection,
  onToast,
}: AgentModalProps) {
  const t = DICTIONARY[locale].modal;

  const [expanded, setExpanded] = useState(false);
  const [mobPane, setMobPane] = useState<"chat" | "flow">("chat");
  const [activeMode, setActiveMode] = useState<AgentMode>("chat");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [selectedMsgId, setSelectedMsgId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [lastRetryPayload, setLastRetryPayload] = useState<{
    mode: AgentMode;
    text: string;
    caseSlug?: string;
    refinement?: string;
  } | null>(null);

  // History overlay state
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [confirmClear, setConfirmClear] = useState(false);

  const feedRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const handledProjectRef = useRef<string | null>(null);

  // Cleanup any in-flight SSE stream on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  // Close on Esc
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  // Auto-scroll chat feed
  useEffect(() => {
    if (feedRef.current) {
      feedRef.current.scrollTop = feedRef.current.scrollHeight;
    }
  }, [messages, loading]);

  const sendMessage = useCallback(
    async (params: {
      mode: AgentMode;
      text: string;
      caseSlug?: string;
      refinement?: string;
      preserveInputOnError?: boolean;
    }) => {
      const cleanText = params.text.trim();
      if (!cleanText || loading) return;

      setExpanded(true);
      setHistoryOpen(false);
      setMobPane("chat");
      setLoading(true);
      setLastRetryPayload({
        mode: params.mode,
        text: cleanText,
        caseSlug: params.caseSlug,
        refinement: params.refinement,
      });

      const userMsgId = makeTempId("u");
      const asstTempId = makeTempId("a");
      const displayUserText = params.refinement
        ? `${cleanText}\n(${params.refinement})`
        : cleanText;

      const userMsg: ChatMessage = {
        message_id: userMsgId,
        role: "user",
        text: displayUserText,
        created_at: new Date().toISOString(),
      };

      const initialFlow: ExecutionFlow = {
        agent_name:
          params.mode === "job_fit"
            ? "JobFitAgent"
            : params.mode === "project_blueprint"
              ? "ProjectArchitectAgent"
              : "ConciergeRootAgent",
        model_name: "gemini-2.5-flash",
        total_latency_ms: 0,
        tokens: { input_tokens: 0, output_tokens: 0, total_tokens: 0 },
        blocked: false,
        nodes: [],
        prompt: { system: "", user: cleanText, tools_and_context: "" },
      };

      const placeholderAsst: ChatMessage = {
        message_id: asstTempId,
        role: "assistant",
        text: "",
        created_at: new Date().toISOString(),
        streaming: true,
        statusLabel: t.thinking,
        flow: initialFlow,
      };

      setMessages((prev) => [...prev, userMsg, placeholderAsst]);
      setSelectedMsgId(asstTempId);
      setInput("");

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      // Keep stable key (asstTempId) for the lifetime of this streaming turn so React 19 Strict Mode
      // double-invoked updaters NEVER drop live SSE frames or perform side effects inside setMessages.
      const streamMsgId = asstTempId;

      try {
        await streamAgentTurn({
          mode: params.mode,
          text: cleanText,
          locale,
          sessionId,
          caseSlug: params.caseSlug,
          refinement: params.refinement,
          signal: controller.signal,
          onEvent: (ev) => {
            if (ev.event === "status") {
              const label = String(ev.data.label || t.thinking);
              setMessages((prev) =>
                prev.map((m) =>
                  m.message_id === streamMsgId ? { ...m, statusLabel: label } : m,
                ),
              );
              return;
            }

            if (ev.event === "trace") {
              const node = ev.data as unknown as FlowNode;
              setMessages((prev) =>
                prev.map((m) => {
                  if (m.message_id !== streamMsgId) return m;
                  const prevFlow = m.flow ?? initialFlow;
                  const existingIdx = prevFlow.nodes.findIndex((n) => n.node_id === node.node_id);
                  const nextNodes =
                    existingIdx >= 0
                      ? prevFlow.nodes.map((n, i) => (i === existingIdx ? node : n))
                      : [...prevFlow.nodes, node];
                  const nextPrompt = node.prompt_preview ?? prevFlow.prompt;
                  return {
                    ...m,
                    blocked: m.blocked || node.status === "blocked",
                    flow: {
                      ...prevFlow,
                      blocked: prevFlow.blocked || node.status === "blocked",
                      nodes: nextNodes,
                      prompt: nextPrompt,
                    },
                  };
                }),
              );
              return;
            }

            if (ev.event === "delta") {
              const chunk = String(ev.data.text || "");
              const replace = Boolean(ev.data.replace);
              setMessages((prev) =>
                prev.map((m) =>
                  m.message_id === streamMsgId
                    ? { ...m, text: replace ? chunk : m.text + chunk }
                    : m,
                ),
              );
              return;
            }

            if (ev.event === "result") {
              const card = ev.data.card as MessageCard | undefined;
              if (card) {
                if (card.handoff_summary) {
                  const hKind =
                    card.kind === "job_fit"
                      ? "job_fit"
                      : card.kind === "project_blueprint"
                        ? "project"
                        : "general";
                  onHandoff(card.handoff_summary.slice(0, 2000), hKind, false);
                }
                const nextPresets =
                  card.kind === "job_fit"
                    ? JOB_FIT_PRESETS[locale]
                    : card.kind === "project_blueprint"
                      ? PROJECT_PRESETS[locale]
                      : undefined;
                setMessages((prev) =>
                  prev.map((m) =>
                    m.message_id === streamMsgId
                      ? { ...m, card, presets: nextPresets ?? m.presets }
                      : m,
                  ),
                );
              }
              return;
            }

            if (ev.event === "ui_action") {
              const action = ev.data as unknown as UIAction;
              if (action.type === "scroll_to" && action.target) {
                onClose();
                setTimeout(() => onNavigateSection(action.target), 120);
              } else if (action.type === "prefill_handoff") {
                onHandoff(cleanText.slice(0, 2000), "general", true);
              }
              return;
            }

            if (ev.event === "error") {
              const code = String(ev.data.code || "upstream_error");
              const msg = String(ev.data.message || t.errGenericDesc);
              const flow = ev.data.flow as ExecutionFlow | undefined;
              const isBlocked = code === "guardrail_blocked";
              setMessages((prev) =>
                prev.map((m) =>
                  m.message_id === streamMsgId
                    ? {
                        ...m,
                        text: msg,
                        blocked: isBlocked,
                        isError: !isBlocked,
                        errorCode: code,
                        streaming: false,
                        flow: flow ?? m.flow,
                      }
                    : m,
                ),
              );
              return;
            }

            if (ev.event === "done") {
              const newSessionId = typeof ev.data.session_id === "string" ? ev.data.session_id : null;
              if (newSessionId) {
                setSessionId(newSessionId);
              }
              const doneFlow = ev.data.flow as ExecutionFlow | undefined;
              const doneTokens = ev.data.tokens as TokenUsage | undefined;
              const totalMs =
                typeof ev.data.total_latency_ms === "number" ? ev.data.total_latency_ms : undefined;
              const handoffSummary =
                typeof ev.data.handoff_summary === "string" ? ev.data.handoff_summary : null;

              if (handoffSummary) {
                const hKind =
                  params.mode === "job_fit"
                    ? "job_fit"
                    : params.mode === "project_blueprint"
                      ? "project"
                      : "general";
                onHandoff(handoffSummary.slice(0, 2000), hKind, false);
              }

              setMessages((prev) =>
                prev.map((m) => {
                  if (m.message_id !== streamMsgId) return m;
                  const mergedFlow =
                    doneFlow ??
                    (m.flow
                      ? {
                          ...m.flow,
                          total_latency_ms: totalMs ?? m.flow.total_latency_ms,
                          tokens: doneTokens ?? m.flow.tokens,
                        }
                      : null);
                  return {
                    ...m,
                    streaming: false,
                    statusLabel: undefined,
                    flow: mergedFlow,
                  };
                }),
              );
            }
          },
        });
      } catch (err) {
        if ((err as Error).name === "AbortError") {
          return;
        }
        const is429 = err instanceof ApiHttpError && err.status === 429;
        if (params.preserveInputOnError !== false) {
          setInput(cleanText);
        }
        setMessages((prev) =>
          prev.map((m) =>
            m.message_id === streamMsgId
              ? {
                  ...m,
                  streaming: false,
                  isError: true,
                  errorCode: is429 ? "rate_limited" : "upstream_error",
                  text: is429 ? t.err429Desc : t.errGenericDesc,
                }
              : m,
          ),
        );
      } finally {
        if (abortRef.current === controller) {
          setLoading(false);
          setMessages((prev) =>
            prev.map((m) =>
              m.message_id === streamMsgId ? { ...m, streaming: false } : m,
            ),
          );
        }
      }
    },
    [loading, locale, sessionId, t.err429Desc, t.errGenericDesc, t.thinking, onClose, onHandoff, onNavigateSection],
  );

  // Trigger project query once per modal open (do NOT re-fire on locale switch)
  useEffect(() => {
    if (!open || !initialProject) return;
    if (handledProjectRef.current === initialProject.slug) return;
    handledProjectRef.current = initialProject.slug;
    setActiveMode("chat");
    void sendMessage({
      mode: "chat",
      text: initialProject.prompt[locale],
      caseSlug: initialProject.slug,
      preserveInputOnError: false,
    });
  }, [open, initialProject, locale, sendMessage]);

  useEffect(() => {
    if (!open) {
      handledProjectRef.current = null;
    }
  }, [open]);

  if (!open) return null;

  function handleQuickOption(optId: string) {
    if (optId === "job") {
      setExpanded(true);
      setActiveMode("job_fit");
      setMobPane("chat");
      const hintId = makeTempId("hint");
      setMessages((prev) => [
        ...prev,
        {
          message_id: hintId,
          role: "assistant",
          text: t.jobPromptHint,
          created_at: new Date().toISOString(),
          presets: JOB_FIT_PRESETS[locale],
        },
      ]);
      setTimeout(() => inputRef.current?.focus(), 60);
      return;
    }

    if (optId === "project") {
      setExpanded(true);
      setActiveMode("project_blueprint");
      setMobPane("chat");
      const hintId = makeTempId("hint");
      setMessages((prev) => [
        ...prev,
        {
          message_id: hintId,
          role: "assistant",
          text: t.projectPromptHint,
          created_at: new Date().toISOString(),
          presets: PROJECT_PRESETS[locale],
        },
      ]);
      setTimeout(() => inputRef.current?.focus(), 60);
      return;
    }

    const promptMap: Record<string, Record<Locale, string>> = {
      exp: {
        "pt-BR": "Apresente a trajetória profissional, empresas e formação acadêmica do Bruno.",
        en: "Present Bruno's professional experience timeline, companies, and education.",
      },
      stack: {
        "pt-BR": "Qual é a stack técnica real do Bruno (core, cloud/produção) e seu nível de idiomas com transparência?",
        en: "What is Bruno's honest tech stack (core, cloud/production) and real language proficiency?",
      },
      cases: {
        "pt-BR": "Mostre um resumo dos principais cases arquiteturais do Bruno (G30, Epigene, Grupo Primo e obruno.dev).",
        en: "Give me an overview of Bruno's flagship architectural case studies (G30, Epigene, Grupo Primo, and obruno.dev).",
      },
    };
    const promptText = promptMap[optId]?.[locale];
    if (promptText) {
      setActiveMode("chat");
      void sendMessage({ mode: "chat", text: promptText, preserveInputOnError: false });
    }
  }

  function handlePresetClick(preset: QuickPreset) {
    setActiveMode(preset.mode);
    void sendMessage({
      mode: preset.mode,
      text: preset.prompt,
      refinement: preset.refinement,
      preserveInputOnError: false,
    });
  }

  function handleComposerSubmit(e?: React.FormEvent) {
    if (e) e.preventDefault();
    if (!input.trim() || loading) return;
    void sendMessage({ mode: activeMode, text: input });
  }

  function handleComposerKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleComposerSubmit();
    }
  }

  async function handleOpenHistory() {
    setExpanded(true);
    setMobPane("chat");
    setHistoryOpen(true);
    setConfirmClear(false);
    setHistoryLoading(true);
    try {
      const items = await listSessions();
      setSessions(items);
    } finally {
      setHistoryLoading(false);
    }
  }

  async function handleLoadSession(sid: string) {
    abortRef.current?.abort();
    setLoading(false);
    setHistoryLoading(true);
    try {
      const detail = await getSessionDetail(sid);
      if (detail) {
        setSessionId(detail.session_id);
        setActiveMode(detail.mode);
        setMessages(detail.messages);
        const lastAsst = [...detail.messages].reverse().find((m) => m.role === "assistant");
        setSelectedMsgId(lastAsst?.message_id ?? null);
        if (detail.latest_handoff) {
          onHandoff(
            detail.latest_handoff,
            detail.mode === "job_fit" ? "job_fit" : detail.mode === "project_blueprint" ? "project" : "general",
            false,
          );
        }
        setHistoryOpen(false);
      }
    } finally {
      setHistoryLoading(false);
    }
  }

  async function handleClearHistory() {
    const ok = await clearAllSessions();
    if (ok) {
      setSessions([]);
      setConfirmClear(false);
      setSessionId(null);
      onToast(t.histCleared);
    }
  }

  function handleNewChat() {
    abortRef.current?.abort();
    setLoading(false);
    setMessages([]);
    setSelectedMsgId(null);
    setSessionId(null);
    setActiveMode("chat");
    setHistoryOpen(false);
    setExpanded(false);
    setMobPane("chat");
    setInput("");
  }

  // Locate selected assistant message + its preceding user message for Flowchart header
  const selectedIdx = messages.findIndex((m) => m.message_id === selectedMsgId);
  const selectedMessage =
    selectedIdx >= 0
      ? messages[selectedIdx]
      : ([...messages].reverse().find((m) => m.role === "assistant" && m.flow) ?? null);
  const selectedUserPrompt = (() => {
    if (!selectedMessage) return "";
    const idx = messages.findIndex((m) => m.message_id === selectedMessage.message_id);
    for (let i = idx - 1; i >= 0; i -= 1) {
      if (messages[i].role === "user") return messages[i].text;
    }
    return "";
  })();

  const composerPlaceholder =
    activeMode === "job_fit"
      ? t.jobPlaceholder
      : activeMode === "project_blueprint"
        ? t.projectPlaceholder
        : t.placeholder;

  return (
    <div
      className="backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="agent-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className={`agent-modal ${expanded ? "expanded" : ""}`}>
        {/* Row 1: Clean Modal Header (ZERO overlap on 390px mobile!) */}
        <div className="m-head">
          <div className="m-id">
            <img src="/bruno-pixel-avatar.png" alt="Bruno avatar" className="m-avatar" />
            <div className="m-title-wrap">
              <div id="agent-modal-title" className="m-title m-title-desk">
                {t.title}
              </div>
              <div className="m-title m-title-mob">{t.mobileTitle}</div>
              <div className="m-sub">{t.sub}</div>
            </div>
          </div>

          <div className="m-actions">
            <button type="button" className="btn btn-g btn-sm" onClick={handleOpenHistory}>
              {t.history}
            </button>
            {expanded ? (
              <button type="button" className="btn btn-g btn-sm" onClick={handleNewChat}>
                {t.newChat}
              </button>
            ) : null}
            <button
              type="button"
              className="icon-b"
              onClick={onClose}
              aria-label={t.close}
            >
              ✕
            </button>
          </div>
        </div>

        {/* Row 2 (Mobile only when expanded): Dedicated Chat | Fluxo ADK switcher — never covers agent icon! */}
        {expanded ? (
          <div className="m-mob-bar">
            <div className="m-mob-tabs" role="tablist" aria-label={t.tabAria}>
              <button
                type="button"
                role="tab"
                aria-selected={mobPane === "chat"}
                className={mobPane === "chat" ? "active" : ""}
                onClick={() => setMobPane("chat")}
              >
                {t.tabChat}
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mobPane === "flow"}
                className={mobPane === "flow" ? "active" : ""}
                onClick={() => setMobPane("flow")}
              >
                {t.tabFlow}
              </button>
            </div>
          </div>
        ) : null}

        {/* STAGE 1 — COMPACT ENTRY */}
        {!expanded ? (
          <>
            <div className="m-compact">
              <div className="compact-hero">
                <img src="/bruno-pixel-avatar.png" alt="Bruno pixel avatar" className="compact-avatar" />
                <p className="compact-greet">{t.greet}</p>
              </div>
              <div className="quick-opts">
                {t.opts.map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    className="q-chip"
                    onClick={() => handleQuickOption(opt.id)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="composer-wrap">
              <form className="composer" onSubmit={handleComposerSubmit}>
                <textarea
                  ref={inputRef}
                  className="comp-input"
                  rows={1}
                  placeholder={t.placeholder}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleComposerKeyDown}
                />
                <button
                  type="submit"
                  className="send-btn"
                  disabled={!input.trim() || loading}
                  aria-label={t.sendAria}
                >
                  ↑
                </button>
              </form>
            </div>
          </>
        ) : (
          /* STAGE 2 — EXPANDED SPLIT 65% CHAT / 35% LIVE ADK FLOWCHART */
          <div className="m-split" data-mob-pane={mobPane}>
            <div className="m-chat-col">
              {/* History Overlay */}
              {historyOpen ? (
                <div className="hist-overlay" role="region" aria-label={t.histTitle}>
                  <div className="flow-head">
                    <span className="flow-head-title">{t.histTitle}</span>
                    <button
                      type="button"
                      className="btn btn-g btn-sm"
                      onClick={() => setHistoryOpen(false)}
                    >
                      ✕
                    </button>
                  </div>

                  <div className="hist-list">
                    {historyLoading ? (
                      <p style={{ fontSize: 13, color: "var(--fg-3)" }}>{t.histLoading}</p>
                    ) : sessions.length === 0 ? (
                      <p style={{ fontSize: 13, color: "var(--fg-3)" }}>{t.histEmpty}</p>
                    ) : (
                      sessions.map((s) => (
                        <button
                          key={s.session_id}
                          type="button"
                          className="hist-item"
                          onClick={() => void handleLoadSession(s.session_id)}
                        >
                          <strong style={{ fontSize: 13.5 }}>{s.title}</strong>
                          <span className="mono" style={{ fontSize: 11, color: "var(--fg-3)" }}>
                            {s.mode} · {s.message_count} msgs ·{" "}
                            {new Date(s.updated_at).toLocaleDateString(locale)}
                          </span>
                        </button>
                      ))
                    )}
                  </div>

                  <div className="hist-foot">
                    {confirmClear ? (
                      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                        <span style={{ fontSize: 12.5, color: "var(--fg-2)" }}>{t.histConfirm}</span>
                        <div style={{ display: "flex", gap: 8 }}>
                          <button
                            type="button"
                            className="btn btn-p btn-sm"
                            onClick={() => void handleClearHistory()}
                          >
                            {t.histYes}
                          </button>
                          <button
                            type="button"
                            className="btn btn-s btn-sm"
                            onClick={() => setConfirmClear(false)}
                          >
                            {t.histNo}
                          </button>
                        </div>
                      </div>
                    ) : (
                      <button
                        type="button"
                        className="btn btn-s btn-sm"
                        disabled={sessions.length === 0}
                        onClick={() => setConfirmClear(true)}
                      >
                        {t.histClear}
                      </button>
                    )}
                  </div>
                </div>
              ) : null}

              {/* Chat Thread */}
              <div className="chat-feed" ref={feedRef}>
                {messages.map((msg) => {
                  if (msg.role === "user") {
                    return (
                      <div key={msg.message_id} className="msg-user">
                        {msg.text}
                      </div>
                    );
                  }

                  const isSelected = selectedMessage?.message_id === msg.message_id;
                  const nodeCount = msg.flow?.nodes.length ?? 0;

                  if (msg.isError) {
                    const is429 = msg.errorCode === "rate_limited";
                    return (
                      <div key={msg.message_id} className="msg-alert" role="alert">
                        <div className="msg-alert-head">
                          <span className="dot err" />
                          <span>{is429 ? t.err429Title : t.errGenericTitle}</span>
                        </div>
                        <p>{msg.text}</p>
                        <div className="preset-row" style={{ marginTop: 2 }}>
                          {lastRetryPayload ? (
                            <button
                              type="button"
                              className="mini-btn solid"
                              onClick={() => void sendMessage(lastRetryPayload)}
                            >
                              {t.retry}
                            </button>
                          ) : null}
                          <button
                            type="button"
                            className="mini-btn"
                            onClick={() =>
                              onHandoff((input || lastRetryPayload?.text || "").slice(0, 2000), "general", true)
                            }
                          >
                            {t.useContact}
                          </button>
                        </div>
                      </div>
                    );
                  }

                  return (
                    <div
                      key={msg.message_id}
                      role="button"
                      tabIndex={0}
                      className={`msg-ai ${isSelected ? "selected" : ""}`}
                      onClick={() => setSelectedMsgId(msg.message_id)}
                      onKeyDown={(e) => {
                        if (e.target !== e.currentTarget) return;
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          setSelectedMsgId(msg.message_id);
                        }
                      }}
                    >
                      {msg.blocked ? (
                        <div className="msg-alert-head" style={{ marginBottom: 6 }}>
                          <span className="dot err" />
                          <span>{t.guardTitle}</span>
                        </div>
                      ) : null}

                      {msg.streaming && !msg.text ? (
                        <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, color: "var(--fg-3)" }}>
                          <span className="spin" />
                          <span>{msg.statusLabel || t.thinking}</span>
                        </div>
                      ) : (
                        <FormattedMessageText text={msg.text} />
                      )}

                      {msg.card ? (
                        <MessageCardView
                          card={msg.card}
                          summaryText={msg.text}
                          locale={locale}
                          onGoToContact={(summary, kind) => onHandoff(summary, kind, true)}
                          onToast={onToast}
                        />
                      ) : null}

                      {msg.presets && msg.presets.length > 0 ? (
                        <div className="preset-row" onClick={(e) => e.stopPropagation()}>
                          {msg.presets.map((p) => (
                            <button
                              key={p.id}
                              type="button"
                              className="mini-btn"
                              disabled={loading}
                              onClick={() => handlePresetClick(p)}
                            >
                              {p.label}
                            </button>
                          ))}
                        </div>
                      ) : null}

                      {msg.flow && nodeCount > 0 ? (
                        <div className="msg-meta">
                          <span>
                            {msg.flow.agent_name} · {nodeCount} {t.steps}
                            {msg.flow.total_latency_ms > 0
                              ? ` · ${(msg.flow.total_latency_ms / 1000).toFixed(2)}s`
                              : ""}
                          </span>
                          <button
                            type="button"
                            className="msg-flow-trigger"
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedMsgId(msg.message_id);
                              setMobPane("flow");
                            }}
                          >
                            {t.viewFlow} →
                          </button>
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div>

              {/* Composer */}
              <div className="composer-wrap">
                {activeMode !== "chat" ? (
                  <div className="mode-banner">
                    <span>
                      {activeMode === "job_fit" ? t.modeChipJob : t.modeChipProject}
                    </span>
                    <button type="button" onClick={() => setActiveMode("chat")}>
                      {t.clearMode}
                    </button>
                  </div>
                ) : null}

                <form className="composer" onSubmit={handleComposerSubmit}>
                  <textarea
                    ref={inputRef}
                    className="comp-input"
                    rows={1}
                    placeholder={composerPlaceholder}
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={handleComposerKeyDown}
                    disabled={loading}
                  />
                  <button
                    type="submit"
                    className="send-btn"
                    disabled={!input.trim() || loading}
                    aria-label={t.sendAria}
                  >
                    {loading ? <span className="spin" /> : "↑"}
                  </button>
                </form>
              </div>
            </div>

            {/* Right Column (35% Desktop / Tab 2 Mobile): Live Google ADK Flowchart */}
            <AdkFlowchart
              locale={locale}
              selectedMessage={selectedMessage}
              selectedUserPrompt={selectedUserPrompt}
            />
          </div>
        )}
      </div>
    </div>
  );
}
