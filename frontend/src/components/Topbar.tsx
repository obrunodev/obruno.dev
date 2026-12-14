"use client";

import { DICTIONARY } from "@/lib/i18n";
import type { Locale, Theme } from "@/lib/types";

interface TopbarProps {
  locale: Locale;
  theme: Theme;
  onLocaleChange: (locale: Locale) => void;
  onThemeToggle: () => void;
}

export function Topbar({ locale, theme, onLocaleChange, onThemeToggle }: TopbarProps) {
  const t = DICTIONARY[locale];

  return (
    <header className="topbar">
      <div className="wrap topbar-in">
        <a href="#top" className="brand" aria-label="obruno.dev">
          <img src="/wolf-logo.png" alt="obruno.dev logo" className="wolf-logo" />
          <span>obruno.dev</span>
        </a>

        <div className="top-right">
          <a className="nav-a" href="#projects">
            {t.nav.projects}
          </a>
          <a className="nav-a" href="#contact">
            {t.nav.contact}
          </a>

          <div className="seg-lang" role="group" aria-label="Idioma / Language">
            <button
              type="button"
              className={locale === "pt-BR" ? "active" : ""}
              aria-pressed={locale === "pt-BR"}
              onClick={() => onLocaleChange("pt-BR")}
            >
              PT
            </button>
            <button
              type="button"
              className={locale === "en" ? "active" : ""}
              aria-pressed={locale === "en"}
              onClick={() => onLocaleChange("en")}
            >
              EN
            </button>
          </div>

          <button
            type="button"
            className="icon-b"
            onClick={onThemeToggle}
            aria-label={theme === "light" ? t.nav.toDark : t.nav.toLight}
          >
            {theme === "light" ? (
              <svg
                width="15"
                height="15"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
              </svg>
            ) : (
              <svg
                width="15"
                height="15"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
              </svg>
            )}
          </button>
        </div>
      </div>
    </header>
  );
}
