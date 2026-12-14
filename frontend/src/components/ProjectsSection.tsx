"use client";

import { DICTIONARY, PROJECTS, type ProjectSummaryItem } from "@/lib/i18n";
import type { Locale } from "@/lib/types";

interface ProjectsSectionProps {
  locale: Locale;
  onSelectProject: (project: ProjectSummaryItem) => void;
}

export function ProjectsSection({ locale, onSelectProject }: ProjectsSectionProps) {
  const t = DICTIONARY[locale].projects;

  return (
    <section id="projects" className="sec">
      <div className="wrap">
        <h2 className="sec-title">{t.title}</h2>
        <div className="proj-grid">
          {PROJECTS.map((project) => (
            <button
              key={project.slug}
              type="button"
              className="proj-card"
              onClick={() => onSelectProject(project)}
            >
              <div className="proj-top">
                <h3 className="proj-name">{project.name}</h3>
                <span className="proj-arrow" aria-hidden="true">
                  ↗
                </span>
              </div>
              <p className="proj-desc">{project.desc[locale]}</p>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
