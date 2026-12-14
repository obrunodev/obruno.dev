"use client";

import type { ReactNode } from "react";

function renderInline(text: string): ReactNode[] {
  // Pure React JSX tokenization for **bold**, `code`, and *italic* (zero dangerouslySetInnerHTML)
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\n]+\*)/g;
  const parts = text.split(pattern);

  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="mono"
          style={{
            fontSize: "0.9em",
            padding: "1px 5px",
            borderRadius: 5,
            background: "var(--bg-sub)",
            border: "1px solid var(--bd)",
          }}
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={idx}>{part.slice(1, -1)}</em>;
    }
    return part;
  });
}

export function FormattedMessageText({ text }: { text: string }) {
  const blocks = text.split(/\n{2,}/);

  return (
    <div className="msg-ai-text" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {blocks.map((block, bIdx) => {
        const lines = block
          .split("\n")
          .map((l) => l.trim())
          .filter(Boolean);
        const isBulletList =
          lines.length > 0 && lines.every((l) => /^[-*•]\s+/.test(l));

        if (isBulletList) {
          return (
            <ul
              key={bIdx}
              style={{
                margin: 0,
                paddingLeft: 18,
                display: "flex",
                flexDirection: "column",
                gap: 5,
              }}
            >
              {lines.map((line, lIdx) => (
                <li key={lIdx}>{renderInline(line.replace(/^[-*•]\s+/, ""))}</li>
              ))}
            </ul>
          );
        }

        return (
          <p key={bIdx} style={{ margin: 0 }}>
            {lines.map((line, lIdx) => (
              <span key={lIdx}>
                {lIdx > 0 ? <br /> : null}
                {/^[-*•]\s+/.test(line) ? (
                  <>• {renderInline(line.replace(/^[-*•]\s+/, ""))}</>
                ) : (
                  renderInline(line)
                )}
              </span>
            ))}
          </p>
        );
      })}
    </div>
  );
}
