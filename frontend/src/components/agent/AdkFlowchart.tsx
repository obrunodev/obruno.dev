"use client";

import { useEffect, useState } from "react";

import { DICTIONARY } from "@/lib/i18n";
import type { ChatMessage, Locale } from "@/lib/types";

interface AdkFlowchartProps {
  locale: Locale;
  selectedMessage: ChatMessage | null;
  selectedUserPrompt: string;
}

export function AdkFlowchart({
  locale,
  selectedMessage,
  selectedUserPrompt,
}: AdkFlowchartProps) {
  const t = DICTIONARY[locale].modal;
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const flow = selectedMessage?.flow ?? null;

  useEffect(() => {
    setSelectedNodeId(null);
  }, [selectedMessage?.message_id]);

  return (
    <aside className="m-flow-col" aria-label={t.flowTitle}>
      <div className="flow-head">
        <span className="flow-head-title">{t.flowTitle}</span>
        <span className="flow-metrics">
          {flow
            ? `${flow.total_latency_ms}ms · ${flow.tokens.input_tokens}/${flow.tokens.output_tokens} tok`
            : "ADK"}
        </span>
      </div>

      <div className="flow-body">
        {!flow || flow.nodes.length === 0 ? (
          <p style={{ fontSize: 13, color: "var(--fg-3)", margin: "12px 0" }}>{t.flowEmpty}</p>
        ) : (
          <>
            {selectedUserPrompt ? (
              <div className="flow-msg-ref" title={selectedUserPrompt}>
                {t.activeMsg} &ldquo;{selectedUserPrompt.slice(0, 44)}
                {selectedUserPrompt.length > 44 ? "…" : ""}&rdquo;
              </div>
            ) : null}

            {flow.nodes.map((node, index) => {
              const isSelected = selectedNodeId === node.node_id;
              const statusDotClass =
                node.status === "blocked" || node.status === "error"
                  ? "err"
                  : node.status === "running"
                    ? "warn"
                    : "ok";
              const canInspect = Boolean(
                node.has_prompt || node.prompt_preview || node.tool_io,
              );
              const promptToInspect = node.prompt_preview || flow.prompt || null;
              const hasToolIo = Boolean(node.tool_io && Object.keys(node.tool_io).length > 0);

              const isToolOnly = !node.has_prompt && !node.prompt_preview && hasToolIo;
              const inspectOpenLabel = isToolOnly ? t.viewToolIo : t.viewPrompt;
              const inspectHideLabel = isToolOnly ? t.hideToolIo : t.hidePrompt;

              return (
                <div key={node.node_id} style={{ flexShrink: 0, width: "100%", minWidth: 0 }}>
                  {index > 0 ? (
                    <div className="f-conn" aria-hidden="true">
                      <svg width="14" height="22" viewBox="0 0 14 22" fill="none">
                        <path
                          d="M7 0V17M7 17L3 13M7 17L11 13"
                          stroke="currentColor"
                          strokeWidth="1.35"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </div>
                  ) : null}

                  <button
                    type="button"
                    className={`f-node ${node.status} ${isSelected ? "selected" : ""}`}
                    onClick={() => setSelectedNodeId(isSelected ? null : node.node_id)}
                  >
                    <div className="f-node-top">
                      <span className="f-node-type">{node.type_label}</span>
                      <span className="f-node-ms">
                        <span className={`dot ${statusDotClass}`} />
                        {node.status === "running"
                          ? "..."
                          : node.status === "blocked"
                            ? "BLOCKED"
                            : `${node.latency_ms}ms`}
                      </span>
                    </div>
                    <div className="f-node-name">{node.name}</div>
                    {node.sub ? <div className="f-node-sub">{node.sub}</div> : null}

                    {canInspect ? (
                      <span className="f-prompt-cta">
                        {isSelected ? inspectHideLabel : inspectOpenLabel}
                      </span>
                    ) : null}
                  </button>

                  {/* Inline Prompt Inspector directly beneath the clicked node */}
                  {isSelected && (promptToInspect || hasToolIo) ? (
                    <div className="prompt-box" role="region" aria-label={t.viewPrompt}>
                      <div className="prompt-box-head">
                        <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>
                          {node.name}
                        </span>
                        <button
                          type="button"
                          className="mini-btn"
                          style={{ minHeight: 24, padding: "0 8px", fontSize: 11, flexShrink: 0 }}
                          onClick={() => setSelectedNodeId(null)}
                        >
                          ✕
                        </button>
                      </div>

                      {hasToolIo ? (
                        <div className="prompt-sec">
                          <div className="prompt-lbl">{t.toolCtx}</div>
                          <pre className="prompt-pre">
                            {JSON.stringify(node.tool_io, null, 2)}
                          </pre>
                        </div>
                      ) : null}

                      {promptToInspect?.system ? (
                        <div className="prompt-sec">
                          <div className="prompt-lbl">{t.sysPrompt}</div>
                          <pre className="prompt-pre">{promptToInspect.system}</pre>
                        </div>
                      ) : null}

                      {promptToInspect?.user ? (
                        <div className="prompt-sec">
                          <div className="prompt-lbl">{t.userPrompt}</div>
                          <pre className="prompt-pre">{promptToInspect.user}</pre>
                        </div>
                      ) : null}

                      {promptToInspect?.tools_and_context ? (
                        <div className="prompt-sec">
                          <div className="prompt-lbl">{t.toolCtx}</div>
                          <pre className="prompt-pre">{promptToInspect.tools_and_context}</pre>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              );
            })}
          </>
        )}
      </div>
    </aside>
  );
}
