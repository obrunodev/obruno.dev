"use client";

import { DICTIONARY } from "@/lib/i18n";
import type { Locale } from "@/lib/types";

interface HeroProps {
  locale: Locale;
  onOpenAgent: () => void;
}

export function Hero({ locale, onOpenAgent }: HeroProps) {
  const t = DICTIONARY[locale].hero;

  return (
    <section className="hero">
      <div className="wrap">
        <p className="hero-name">Bruno R. Pianca</p>
        <h1 className="hero-h1">{t.h1}</h1>
        <p className="hero-sub">{t.sub}</p>
        <div className="hero-actions">
          <button type="button" className="btn btn-p" onClick={onOpenAgent}>
            {t.cta}
          </button>
          <a href="#projects" className="link-quiet">
            {t.projects}
          </a>
        </div>
      </div>
    </section>
  );
}
