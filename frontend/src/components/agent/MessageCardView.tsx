"use client";

import { useState } from "react";

import { createShareLink } from "@/lib/api-client";
import { DICTIONARY } from "@/lib/i18n";
import type { Locale, MessageCard } from "@/lib/types";

interface MessageCardViewProps {
  card: MessageCard;
  summaryText: string;
  locale: Locale;
  onGoToContact: (summary: string, kind: "job_fit" | "project" | "general") => void;
  onToast: (msg: string) => void;
}

export function MessageCardView({
  card,
  summaryText,
  locale,
  onGoToContact,
  onToast,
}: MessageCardViewProps) {
  const t = DICTIONARY[locale].modal;
  const [sharing, setSharing] = useState(false);

  const canShare = card.kind === "job_fit" || card.kind === "project_blueprint";
  const contactKind =
    card.kind === "job_fit"
      ? "job_fit"
      : card.kind === "project_blueprint"
        ? "project"
        : "general";

  async function handleShare(e: React.MouseEvent) {
    e.stopPropagation();
    if (!canShare || sharing) return;
    setSharing(true);
    try {
      const record = await createShareLink({
        kind: card.kind as "job_fit" | "project_blueprint",
        locale,
        card,
        summaryText,
      });
      const url = `${window.location.origin}/share/${record.share_token}`;
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(url);
      }
      onToast(t.shareCopied);
    } catch {
      onToast(locale === "pt-BR" ? "Não foi possível gerar o link agora." : "Could not create share link.");
    } finally {
      setSharing(false);
    }
  }

  function handleHandoff(e: React.MouseEvent) {
    e.stopPropagation();
    onGoToContact(card.handoff_summary || summaryText, contactKind);
  }

  return (
    <div className="msg-card" onClick={(e) => e.stopPropagation()}>
      <div className="msg-card-head">
        <h4 className="msg-card-title">{card.title}</h4>
        <span className={`pill ${card.badge_tier === "inv" ? "pill-inv" : ""}`}>
          {card.badge_tier !== "inv" ? <span className={`dot ${card.badge_tier}`} /> : null}
          {card.badge}
        </span>
      </div>

      <div className="two-col-mini">
        <div className="mini-box">
          <h5>
            <span className={`dot ${card.left_tier}`} />
            {card.left_title}
          </h5>
          <ul className="kv-list">
            {card.left_items.map((item, idx) => (
              <li key={idx}>• {item}</li>
            ))}
          </ul>
        </div>

        <div className="mini-box">
          <h5>
            <span className={`dot ${card.right_tier}`} />
            {card.right_title}
          </h5>
          <ul className="kv-list">
            {card.right_items.map((item, idx) => (
              <li key={idx}>• {item}</li>
            ))}
          </ul>
        </div>
      </div>

      {card.handoff_summary || canShare ? (
        <div className="preset-row" style={{ marginTop: 2 }}>
          {card.handoff_summary ? (
            <button type="button" className="mini-btn solid" onClick={handleHandoff}>
              {t.useContact}
            </button>
          ) : null}
          {canShare ? (
            <button type="button" className="mini-btn" disabled={sharing} onClick={handleShare}>
              {sharing ? "..." : t.share}
            </button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
