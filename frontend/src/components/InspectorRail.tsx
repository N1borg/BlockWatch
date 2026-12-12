"use client";

import React, { useState } from "react";
import {
  ArrowUpRight,
  BookOpenText,
  Check,
  Copy,
  EnvelopeSimple,
  LinkSimple,
  PaperPlaneTilt,
} from "@phosphor-icons/react";
import type {
  CivicCard,
  CommentStance,
  CommentTone,
  DraftedComment,
  Language,
} from "@/types/brief";
import { UI_COPY } from "@/lib/i18n";

export type InspectorTab = "draft" | "sources" | "glossary";

interface InspectorRailProps {
  card: CivicCard;
  allCards: CivicCard[];
  language: Language;
  activeTab: InspectorTab;
  onTabChange: (tab: InspectorTab) => void;
  stance: CommentStance;
  tone: CommentTone;
  onStanceChange: (stance: CommentStance) => void;
  onToneChange: (tone: CommentTone) => void;
  draft: DraftedComment;
  onDraftChange: (next: DraftedComment) => void;
  isDraftLoading: boolean;
  highlightedTerm: string | null;
}

function getHostLabel(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export function InspectorRail({
  card,
  allCards,
  language,
  activeTab,
  onTabChange,
  stance,
  tone,
  onStanceChange,
  onToneChange,
  draft,
  onDraftChange,
  isDraftLoading,
  highlightedTerm,
}: InspectorRailProps) {
  const t = UI_COPY[language];
  const [copied, setCopied] = useState(false);
  const [showAllSources, setShowAllSources] = useState(false);

  const cardTitle = language === "es" && card.es?.title ? card.es.title : card.title;

  const handleCopy = async () => {
    const fullText = `To: ${draft.to}\nSubject: ${draft.subject}\n\n${draft.body}`;
    try {
      await navigator.clipboard.writeText(fullText);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  const mailtoHref = `mailto:${encodeURIComponent(draft.to)}?subject=${encodeURIComponent(
    draft.subject
  )}&body=${encodeURIComponent(draft.body)}`;

  const glossaryItems = card.glossary && card.glossary.length > 0
    ? card.glossary
    : allCards.flatMap((c) => c.glossary ?? []);

  const uniqueSources = showAllSources
    ? Array.from(
        new Map(
          allCards.flatMap((c) => c.sources).map((s) => [s.url, s])
        ).values()
      )
    : card.sources;

  return (
    <aside className="rounded-[10px] border border-[#E5E4DE] bg-white lg:sticky lg:top-6 overflow-hidden">
      {/* Segmented Inspector Tabs */}
      <div className="border-b border-[#E5E4DE] bg-[#FBFBF9] px-3 pt-2.5 flex items-center gap-1">
        <button
          type="button"
          onClick={() => onTabChange("draft")}
          className={`inline-flex items-center gap-1.5 px-3 py-2 text-[13px] font-medium border-b-2 transition-colors cursor-pointer ${
            activeTab === "draft"
              ? "border-[#141413] text-[#141413]"
              : "border-transparent text-[#6E6C66] hover:text-[#141413]"
          }`}
        >
          <PaperPlaneTilt size={14} weight={activeTab === "draft" ? "fill" : "regular"} />
          <span>{t.tabDraft}</span>
        </button>

        <button
          type="button"
          onClick={() => onTabChange("sources")}
          className={`inline-flex items-center gap-1.5 px-3 py-2 text-[13px] font-medium border-b-2 transition-colors cursor-pointer ${
            activeTab === "sources"
              ? "border-[#141413] text-[#141413]"
              : "border-transparent text-[#6E6C66] hover:text-[#141413]"
          }`}
        >
          <LinkSimple size={14} weight="regular" />
          <span>
            {t.tabSources} ({card.sources.length})
          </span>
        </button>

        <button
          type="button"
          onClick={() => onTabChange("glossary")}
          className={`inline-flex items-center gap-1.5 px-3 py-2 text-[13px] font-medium border-b-2 transition-colors cursor-pointer ${
            activeTab === "glossary"
              ? "border-[#2558B8] text-[#2558B8]"
              : "border-transparent text-[#6E6C66] hover:text-[#141413]"
          }`}
        >
          <BookOpenText size={14} weight="regular" />
          <span>{t.tabGlossary}</span>
        </button>
      </div>

      {/* Selected Context Header */}
      <div className="px-5 py-3.5 border-b border-[#ECEBE6] bg-[#F9F9F7]">
        <div className="flex items-center justify-between gap-2">
          <span className="font-mono text-[11px] text-[#2558B8] font-medium">
            #{card.project_number}
          </span>
          <span className="font-mono text-[11px] text-[#84827B] truncate">
            {card.council_member}
          </span>
        </div>
        <p className="text-[13.5px] font-medium text-[#141413] mt-1 leading-snug">
          {cardTitle}
        </p>
      </div>

      {/* Tab Body */}
      {activeTab === "draft" && (
        <div className="p-5 space-y-4">
          {/* Stance + Tone controls */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <span className="block font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#84827B] mb-1.5">
                {t.stanceLabel}
              </span>
              <div className="inline-flex w-full rounded-[6px] border border-[#E5E4DE] bg-[#F9F9F7] p-0.5">
                {(
                  [
                    ["concern", t.stanceConcern],
                    ["support", t.stanceSupport],
                    ["question", t.stanceQuestion],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => onStanceChange(key)}
                    className={`flex-1 text-[12px] font-medium py-1 px-2 rounded-[4px] transition-colors cursor-pointer ${
                      stance === key
                        ? "bg-white text-[#141413] border border-[#E5E4DE]"
                        : "text-[#6E6C66] hover:text-[#141413]"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <span className="block font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#84827B] mb-1.5">
                {t.toneLabel}
              </span>
              <div className="inline-flex w-full rounded-[6px] border border-[#E5E4DE] bg-[#F9F9F7] p-0.5">
                {(
                  [
                    ["neighbor", t.toneNeighbor],
                    ["concise", t.toneConcise],
                    ["detailed", t.toneDetailed],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => onToneChange(key)}
                    className={`flex-1 text-[12px] font-medium py-1 px-2 rounded-[4px] transition-colors cursor-pointer ${
                      tone === key
                        ? "bg-white text-[#141413] border border-[#E5E4DE]"
                        : "text-[#6E6C66] hover:text-[#141413]"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Recipient */}
          <div className="flex items-center justify-between gap-2 text-[13px] px-3 py-2 rounded-[6px] bg-[#F9F9F7] border border-[#E5E4DE]">
            <span className="text-[#84827B] font-mono text-[11px] uppercase">
              {t.recipientLabel}
            </span>
            <span className="font-mono text-[12px] text-[#141413] truncate">
              {draft.to}
            </span>
          </div>

          {/* Subject */}
          <div>
            <label
              htmlFor="draft-subject"
              className="block font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#84827B] mb-1.5"
            >
              {t.subjectLabel}
            </label>
            <input
              id="draft-subject"
              type="text"
              value={draft.subject}
              onChange={(e) => onDraftChange({ ...draft, subject: e.target.value })}
              className="w-full rounded-[6px] border border-[#E5E4DE] bg-white px-3 py-2 text-[13px] text-[#141413] focus:outline-none focus:border-[#2558B8]"
            />
          </div>

          {/* Editable Body */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label
                htmlFor="draft-body"
                className="font-mono text-[10.5px] uppercase tracking-[0.08em] text-[#84827B]"
              >
                {t.bodyLabel}
              </label>
              {isDraftLoading && (
                <span className="font-mono text-[11px] text-[#2558B8]">{t.drafting}</span>
              )}
            </div>
            <textarea
              id="draft-body"
              rows={9}
              value={draft.body}
              onChange={(e) => onDraftChange({ ...draft, body: e.target.value })}
              className="w-full rounded-[6px] border border-[#E5E4DE] bg-white px-3 py-2.5 text-[13.5px] leading-[1.6] text-[#141413] focus:outline-none focus:border-[#2558B8] resize-y"
            />
          </div>

          {/* Actions */}
          <div className="flex items-center gap-2.5 pt-1">
            <button
              type="button"
              onClick={handleCopy}
              className="flex-1 inline-flex items-center justify-center gap-1.5 bg-[#141413] text-white text-[13px] font-medium px-4 py-2.5 rounded-[6px] hover:bg-[#2B2A28] transition-transform active:scale-[0.98] cursor-pointer"
            >
              {copied ? <Check size={15} weight="bold" /> : <Copy size={15} weight="regular" />}
              <span>{copied ? t.copied : t.copyEmail}</span>
            </button>

            <a
              href={mailtoHref}
              className="inline-flex items-center justify-center gap-1.5 border border-[#E5E4DE] bg-white text-[#141413] text-[13px] font-medium px-4 py-2.5 rounded-[6px] hover:bg-[#F3F2EE] transition-colors"
            >
              <EnvelopeSimple size={15} weight="regular" />
              <span>{t.openMail}</span>
            </a>
          </div>
        </div>
      )}

      {activeTab === "sources" && (
        <div className="p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[13px] text-[#575652] leading-snug">{t.sourcesIntro}</p>
          </div>

          <div className="inline-flex rounded-[6px] border border-[#E5E4DE] bg-[#F9F9F7] p-0.5">
            <button
              type="button"
              onClick={() => setShowAllSources(false)}
              className={`text-[12px] font-medium px-2.5 py-1 rounded-[4px] cursor-pointer ${
                !showAllSources
                  ? "bg-white text-[#141413] border border-[#E5E4DE]"
                  : "text-[#6E6C66]"
              }`}
            >
              {t.selectedCardSources}
            </button>
            <button
              type="button"
              onClick={() => setShowAllSources(true)}
              className={`text-[12px] font-medium px-2.5 py-1 rounded-[4px] cursor-pointer ${
                showAllSources
                  ? "bg-white text-[#141413] border border-[#E5E4DE]"
                  : "text-[#6E6C66]"
              }`}
            >
              {t.allBriefSources}
            </button>
          </div>

          <ul className="divide-y divide-[#ECEBE6] border border-[#E5E4DE] rounded-[8px]">
            {uniqueSources.map((src) => (
              <li key={src.url}>
                <a
                  href={src.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-start justify-between gap-3 p-3.5 hover:bg-[#F9F9F7] transition-colors group"
                >
                  <div className="min-w-0">
                    <p className="text-[13.5px] font-medium text-[#141413] group-hover:text-[#2558B8] transition-colors leading-snug">
                      {src.title}
                    </p>
                    <p className="font-mono text-[11px] text-[#84827B] mt-1 truncate">
                      {getHostLabel(src.url)}
                    </p>
                  </div>
                  <ArrowUpRight
                    size={15}
                    className="shrink-0 text-[#84827B] group-hover:text-[#2558B8] mt-0.5"
                  />
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}

      {activeTab === "glossary" && (
        <div className="p-5 space-y-4">
          <p className="text-[13px] text-[#575652] leading-snug">{t.glossaryIntro}</p>

          <div className="space-y-2.5">
            {glossaryItems.map((item) => {
              const isHighlighted =
                highlightedTerm &&
                item.term.toLowerCase() === highlightedTerm.toLowerCase();
              const explanation =
                language === "es" && item.plain_spanish
                  ? item.plain_spanish
                  : item.plain_english;

              return (
                <div
                  key={item.term}
                  className={`rounded-[8px] border p-3.5 transition-colors ${
                    isHighlighted
                      ? "border-[#2558B8] bg-[#EEF3FC]"
                      : "border-[#E5E4DE] bg-[#F9F9F7]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="font-mono text-[12px] font-semibold text-[#141413]">
                      {item.term}
                    </span>
                    {isHighlighted && (
                      <span className="font-mono text-[10px] uppercase tracking-wider text-[#2558B8]">
                        Selected
                      </span>
                    )}
                  </div>
                  <p className="text-[13px] leading-[1.55] text-[#575652]">{explanation}</p>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </aside>
  );
}
