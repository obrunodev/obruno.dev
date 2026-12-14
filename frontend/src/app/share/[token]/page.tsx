import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { buildBackendHeaders, getBackendBaseUrl } from "@/lib/server/backend";
import type { ShareRecord } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Shared Report — obruno.dev",
  robots: {
    index: false,
    follow: false,
  },
};

async function fetchSharedReport(token: string): Promise<ShareRecord | null> {
  try {
    const headers = await buildBackendHeaders();
    const res = await fetch(
      `${getBackendBaseUrl()}/api/v1/shares/${encodeURIComponent(token)}`,
      { headers, cache: "no-store" },
    );
    if (!res.ok) return null;
    return (await res.json()) as ShareRecord;
  } catch {
    return null;
  }
}

export default async function SharedReportPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  const record = await fetchSharedReport(token);

  if (!record) {
    notFound();
  }

  const isPt = record.locale === "pt-BR";
  const { card } = record;

  return (
    <div style={{ minHeight: "100vh", background: "var(--bg)", color: "var(--fg)" }}>
      <header className="topbar">
        <div className="wrap topbar-in">
          <Link href="/" className="brand">
            <img src="/wolf-logo.png" alt="obruno.dev" className="wolf-logo" />
            <span>obruno.dev</span>
          </Link>
          <Link href="/" className="btn btn-s btn-sm">
            {isPt ? "Abrir portfólio" : "Open portfolio"}
          </Link>
        </div>
      </header>

      <main className="wrap" style={{ paddingTop: 56, paddingBottom: 80 }}>
        <p className="mono" style={{ fontSize: 12, color: "var(--fg-3)", marginBottom: 10 }}>
          {isPt
            ? "Relatório compartilhado · Google ADK · válido por 30 dias"
            : "Shared report · Google ADK · valid for 30 days"}
        </p>
        <h1 className="sec-title" style={{ marginBottom: 12 }}>
          {card.title}
        </h1>
        <p style={{ fontSize: 15, lineHeight: 1.6, color: "var(--fg-2)", maxWidth: 680 }}>
          {record.summary_text}
        </p>

        <div className="msg-card" style={{ marginTop: 24, padding: 20 }}>
          <div className="msg-card-head">
            <h2 className="msg-card-title">{card.title}</h2>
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
        </div>
      </main>
    </div>
  );
}
