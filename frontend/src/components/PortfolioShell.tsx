"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { ProjectSummaryItem } from "@/lib/i18n";
import type { Locale, Theme } from "@/lib/types";
import { ContactSection } from "./ContactSection";
import { Hero } from "./Hero";
import { ProjectsSection } from "./ProjectsSection";
import { Topbar } from "./Topbar";
import { AgentModal } from "./agent/AgentModal";
import { PixelMascot } from "./agent/PixelMascot";

export function PortfolioShell() {
  const [locale, setLocale] = useState<Locale>("pt-BR");
  const [theme, setTheme] = useState<Theme>("light");
  const [modalOpen, setModalOpen] = useState(false);
  const [activeProject, setActiveProject] = useState<ProjectSummaryItem | null>(null);
  const [handoffText, setHandoffText] = useState("");
  const [handoffType, setHandoffType] = useState<"job_fit" | "project" | "general">("general");
  const [toastMsg, setToastMsg] = useState("");
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToastMsg(""), 2800);
  }, []);

  const handleOpenAgent = useCallback(() => {
    setActiveProject(null);
    setModalOpen(true);
  }, []);

  const handleSelectProject = useCallback((project: ProjectSummaryItem) => {
    setActiveProject(project);
    setModalOpen(true);
  }, []);

  const handleNavigateSection = useCallback((target: string) => {
    const el = document.getElementById(target);
    if (el) {
      el.scrollIntoView({ behavior: "smooth" });
    }
  }, []);

  const handleHandoff = useCallback(
    (summary: string, kind: "job_fit" | "project" | "general", navigate = false) => {
      if (summary.trim()) {
        setHandoffText(summary.trim());
        setHandoffType(kind);
      }
      if (navigate) {
        setModalOpen(false);
        setTimeout(() => {
          document.getElementById("contact")?.scrollIntoView({ behavior: "smooth" });
        }, 120);
      }
    },
    [],
  );

  return (
    <div id="top" style={{ minHeight: "100vh", background: "var(--bg)", color: "var(--fg)" }}>
      <Topbar
        locale={locale}
        theme={theme}
        onLocaleChange={setLocale}
        onThemeToggle={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
      />

      <main>
        <Hero locale={locale} onOpenAgent={handleOpenAgent} />
        <ProjectsSection locale={locale} onSelectProject={handleSelectProject} />
        <ContactSection
          locale={locale}
          handoffText={handoffText}
          handoffType={handoffType}
          onToast={showToast}
        />
      </main>

      <footer className="footer">
        <div
          className="wrap"
          style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}
        >
          <span className="mono">obruno.dev</span>
          <span className="mono">Bruno R. Pianca</span>
        </div>
      </footer>

      {!modalOpen ? <PixelMascot locale={locale} onClick={handleOpenAgent} /> : null}

      <AgentModal
        open={modalOpen}
        locale={locale}
        initialProject={activeProject}
        onClose={() => setModalOpen(false)}
        onHandoff={handleHandoff}
        onNavigateSection={handleNavigateSection}
        onToast={showToast}
      />

      <div className={`toast ${toastMsg ? "show" : ""}`} role="status" aria-live="polite">
        {toastMsg}
      </div>
    </div>
  );
}
