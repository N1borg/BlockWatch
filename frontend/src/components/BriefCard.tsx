"use client";

import React from "react";
import {
  BookOpenText,
  CalendarBlank,
  LinkSimple,
  PaperPlaneTilt,
} from "@phosphor-icons/react";
import type { CivicCard, GlossaryItem, Language } from "@/types/brief";
import { getDeadlineMeta, UI_COPY } from "@/lib/i18n";

interface BriefCardProps {
  card: CivicCard;
  language: Language;
  selected: boolean;
  onSelectForDraft: (card: CivicCard) => void;
  onSelectForSources: (card: CivicCard) => void;
  onSelectGlossaryTerm: (card: CivicCard, term?: string) => void;
}

function renderWithGlossaryHighlights(
  text: string,
  glossary: GlossaryItem[] | undefined,
  onTermClick: (term: string) => void
): React.ReactNode {
  if (!glossary || glossary.length === 0) return text;

  const escaped = glossary
    .map((g) => g.term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
    .sort((a, b) => b.length - a.length);
  if (escaped.length === 0) return text;

  const regex = new RegExp(`\\b(${escaped.join("|")})\\b`, "g");
  const parts = text.split(regex);

  return parts.map((part, idx) => {
    const match = glossary.find((g) => g.term.toLowerCase() === part.toLowerCase());
    if (!match) return <React.Fragment key={idx}>{part}</React.Fragment>;
    return (
      <button
        key={idx}
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          onTermClick(match.term);
        }}
        className="inline border-b border-dashed border-[#2558B8] text-[#141413] font-medium hover:bg-[#EEF3FC] hover:text-[#2558B8] transition-colors rounded-[2px] px-0.5 cursor-pointer"
        title="Explain civic term"
      >
        {part}
      </button>
    );
  });
}

export function BriefCard({
  card,
  language,
  selected,
  onSelectForDraft,
  onSelectForSources,
  onSelectGlossaryTerm,
}: BriefCardProps) {
  const t = UI_COPY[language];
  const title = language === "es" && card.es?.title ? card.es.title : card.title;
  const category =
    language === "es" && card.es?.category ? card.es.category : card.category || "Civic Notice";
  const whatsHappening =
    language === "es" && card.es?.whats_happening
      ? card.es.whats_happening
      : card.whats_happening;
  const whyItMatters =
    language === "es" && card.es?.why_it_matters
      ? card.es.why_it_matters
      : card.why_it_matters;

  const deadlineMeta = getDeadlineMeta(card.deadline, language);

  return (
    <article
      onClick={() => onSelectForDraft(card)}
      className={`group rounded-[10px] border bg-white p-5 sm:p-6 transition-colors cursor-pointer ${
        selected
          ? "border-[#141413] ring-1 ring-[#141413]/10"
          : "border-[#E5E4DE] hover:border-[#CFCDC4]"
      }`}
    >
      {/* Top metadata row */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2 text-xs">
          <span className="font-medium text-[#575652] bg-[#F3F2EE] px-2 py-0.5 rounded-[4px]">
            {category}
          </span>
          <span className="font-mono text-[11px] text-[#84827B] tracking-tight">
            {t.projectPrefix} #{card.project_number}
          </span>
        </div>

        <div
          className={`inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-0.5 rounded-[4px] border ${
            deadlineMeta.urgent
              ? "bg-[#FDF3E7] text-[#944E00] border-[#F3DEC2]"
              : "bg-[#F3F2EE] text-[#575652] border-[#E5E4DE]"
          }`}
        >
          <CalendarBlank size={13} weight="regular" />
          <span className="font-mono text-[11px]">{deadlineMeta.formatted}</span>
          <span className="text-[11px] opacity-80">· {deadlineMeta.badge}</span>
        </div>
      </div>

      {/* Title */}
      <h2 className="text-[18px] leading-[1.3] font-semibold tracking-[-0.015em] text-[#141413] mb-3.5">
        {title}
      </h2>

      {/* What's happening */}
      <div className="space-y-3 text-[14.5px] leading-[1.6] text-[#353431]">
        <div>
          <span className="block font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#84827B] mb-1">
            {t.whatsHappening}
          </span>
          <p>
            {language === "en"
              ? renderWithGlossaryHighlights(whatsHappening, card.glossary, (term) =>
                  onSelectGlossaryTerm(card, term)
                )
              : whatsHappening}
          </p>
        </div>

        {/* Why it matters */}
        <div className="border-l-2 border-[#D4D2CA] pl-3.5 py-0.5">
          <span className="block font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#84827B] mb-1">
            {t.whyItMatters}
          </span>
          <p className="text-[#575652]">{whyItMatters}</p>
        </div>
      </div>

      {/* Action bar */}
      <div className="mt-5 pt-4 border-t border-[#ECEBE6] flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onSelectForDraft(card);
            }}
            className={`inline-flex items-center gap-1.5 text-[13px] font-medium px-3.5 py-1.5 rounded-[6px] transition-transform active:scale-[0.98] cursor-pointer ${
              selected
                ? "bg-[#141413] text-white hover:bg-[#2B2A28]"
                : "bg-[#F3F2EE] text-[#141413] hover:bg-[#E8E6DF]"
            }`}
          >
            <PaperPlaneTilt size={14} weight="bold" />
            <span>{t.draftComment}</span>
          </button>

          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onSelectForSources(card);
            }}
            className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[#575652] hover:text-[#141413] px-2.5 py-1.5 rounded-[6px] hover:bg-[#F3F2EE] transition-colors cursor-pointer"
          >
            <LinkSimple size={14} weight="regular" />
            <span>
              {t.sourcesLabel} ({card.sources.length})
            </span>
          </button>

          {card.glossary && card.glossary.length > 0 && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSelectGlossaryTerm(card);
              }}
              className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[#2558B8] hover:bg-[#EEF3FC] px-2.5 py-1.5 rounded-[6px] transition-colors cursor-pointer"
            >
              <BookOpenText size={14} weight="regular" />
              <span>
                {t.glossaryLabel} ({card.glossary.length})
              </span>
            </button>
          )}
        </div>

        <span className="font-mono text-[11px] text-[#84827B] hidden sm:inline">
          {card.council_member}
        </span>
      </div>
    </article>
  );
}
