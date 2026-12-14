"use client";

import { useEffect, useRef, useState } from "react";

import { submitLead } from "@/lib/api-client";
import { DICTIONARY } from "@/lib/i18n";
import type { Locale } from "@/lib/types";

interface ContactSectionProps {
  locale: Locale;
  handoffText: string;
  handoffType: "job_fit" | "project" | "general";
  onToast: (msg: string) => void;
}

function generateRequestId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `req_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

export function ContactSection({
  locale,
  handoffText,
  handoffType,
  onToast,
}: ContactSectionProps) {
  const t = DICTIONARY[locale].contact;
  const [name, setName] = useState("");
  const [channel, setChannel] = useState("");
  const [message, setMessage] = useState("");
  const [userEditedMessage, setUserEditedMessage] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const requestIdRef = useRef<string>(generateRequestId());
  const lastAppliedHandoffRef = useRef<string>("");

  // Silent contextual prefill without any explanatory box or banner (only on NEW handoff text)
  useEffect(() => {
    if (handoffText && handoffText !== lastAppliedHandoffRef.current && !userEditedMessage) {
      lastAppliedHandoffRef.current = handoffText;
      setMessage(handoffText.slice(0, 2000));
    }
  }, [handoffText, userEditedMessage]);

  const whatsappHref = handoffText
    ? `https://wa.me/5511937183232?text=${encodeURIComponent(handoffText)}`
    : "https://wa.me/5511937183232";

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (submitting) return;

    const cleanName = name.trim();
    const cleanChannel = channel.trim();
    const cleanMsg = message.trim();

    if (cleanName.length < 2 || cleanChannel.length < 4) {
      setStatusMsg(t.invalid);
      return;
    }

    const contactChannel = cleanChannel.includes("@")
      ? "email"
      : /^\+?[\d\s()-]{8,}$/.test(cleanChannel)
        ? "whatsapp"
        : "other";

    setSubmitting(true);
    setStatusMsg("");
    try {
      await submitLead({
        name: cleanName,
        contact: cleanChannel,
        contact_channel: contactChannel,
        message: cleanMsg,
        context_type: handoffText ? handoffType : "general",
        context_summary: handoffText || undefined,
        client_request_id: requestIdRef.current,
      });
      requestIdRef.current = generateRequestId();
      setName("");
      setChannel("");
      setMessage("");
      setUserEditedMessage(false);
      setStatusMsg(t.sent);
      onToast(t.sent);
    } catch {
      setStatusMsg(t.error);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section id="contact" className="sec">
      <div className="wrap">
        <h2 className="sec-title">{t.title}</h2>
        <div className="contact-grid">
          <form className="form" onSubmit={handleSubmit} noValidate>
            <div className="field">
              <label htmlFor="c-name">{t.name}</label>
              <input
                id="c-name"
                className="input"
                type="text"
                placeholder={t.namePh}
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label htmlFor="c-channel">{t.channel}</label>
              <input
                id="c-channel"
                className="input"
                type="text"
                placeholder={t.channelPh}
                value={channel}
                onChange={(e) => setChannel(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label htmlFor="c-msg">{t.msg}</label>
              <textarea
                id="c-msg"
                className="textarea"
                placeholder={t.msgPh}
                value={message}
                onChange={(e) => {
                  setUserEditedMessage(true);
                  setMessage(e.target.value);
                }}
              />
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap", marginTop: 4 }}>
              <button type="submit" className="btn btn-p" disabled={submitting}>
                {submitting ? t.sending : t.send}
              </button>
              {statusMsg ? (
                <span role="status" aria-live="polite" style={{ fontSize: 13, color: "var(--fg-3)" }}>
                  {statusMsg}
                </span>
              ) : null}
            </div>
          </form>

          <div className="contact-links">
            <a className="c-link" href={whatsappHref} target="_blank" rel="noopener noreferrer">
              <span>WhatsApp</span>
              <span className="c-val">+55 11 93718-3232 ↗</span>
            </a>
            <a className="c-link" href="mailto:brunorpdev@gmail.com">
              <span>E-mail</span>
              <span className="c-val">brunorpdev@gmail.com ↗</span>
            </a>
            <a
              className="c-link"
              href="https://linkedin.com/in/brunorpdev"
              target="_blank"
              rel="noopener noreferrer"
            >
              <span>LinkedIn</span>
              <span className="c-val">linkedin.com/in/brunorpdev ↗</span>
            </a>
            <a
              className="c-link"
              href="https://github.com/obrunodev"
              target="_blank"
              rel="noopener noreferrer"
            >
              <span>GitHub</span>
              <span className="c-val">github.com/obrunodev ↗</span>
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}
