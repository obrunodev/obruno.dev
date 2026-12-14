"use client";

import { DICTIONARY } from "@/lib/i18n";
import type { Locale } from "@/lib/types";

interface PixelMascotProps {
  locale: Locale;
  onClick: () => void;
}

export function PixelMascot({ locale, onClick }: PixelMascotProps) {
  const t = DICTIONARY[locale].mascot;

  return (
    <div className="mascot-wrap">
      <span className="mascot-tip" aria-hidden="true">
        {t.tip}
      </span>
      <button type="button" className="mascot-btn" onClick={onClick} aria-label={t.aria}>
        <img src="/bruno-pixel-avatar.png" alt="Bruno pixel avatar" className="mascot-img" />
      </button>
    </div>
  );
}
