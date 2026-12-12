"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import {
  Buildings,
  CalendarCheck,
  MagnifyingGlass,
  MapPin,
  Translate,
} from "@phosphor-icons/react";
import type {
  BlockWatchBrief,
  CivicCard,
  CommentStance,
  CommentTone,
  DraftedComment,
  Language,
} from "@/types/brief";
import { getDeadlineMeta, UI_COPY } from "@/lib/i18n";
import { BriefCard } from "@/components/BriefCard";
import { InspectorRail, type InspectorTab } from "@/components/InspectorRail";

const ADDRESS_PRESETS = [
  "2205 NW Market St, Ballard",
  "4512 Brooklyn Ave NE, U District",
  "1420 E Pine St, Capitol Hill",
];

function buildInitialDraft(card: CivicCard, address: string, language: Language): DraftedComment {
  const email = card.council_email || "dan.strauss@seattle.gov";
  const blockLine = address.trim() || "Ballard";
  if (language === "es") {
    const titleEs = card.es?.title || card.title;
    return {
      to: email,
      subject: `Comentario público — Proyecto #${card.project_number} (${titleEs})`,
      body: `Estimado/a representante (${card.council_member}):\n\nLe escribo como residente cerca de ${blockLine} respecto al Proyecto #${card.project_number}: ${titleEs} (fecha límite: ${card.deadline}).\n\nComparto mi preocupación sobre el impacto en el tráfico peatonal, la visibilidad en los cruces y la pérdida de estacionamiento o árboles en la cuadra.\n\nAgradezco mucho que incluya la perspectiva de quienes caminamos y vivimos en esta cuadra todos los días.\n\nAtentamente,\nResidente de ${blockLine}`,
    };
  }
  return {
    to: email,
    subject: `Public Comment — Project #${card.project_number} (${card.title})`,
    body: `Dear ${card.council_member},\n\nI am writing as a resident near ${blockLine} regarding Project #${card.project_number}: ${card.title} (public comment deadline: ${card.deadline}).\n\nI am asking the city to require clear mitigation for sidewalk safety, alley loading noise, and street-tree preservation before approving final plans.\n\nAs someone who walks this corridor daily, I appreciate your office making sure nearby residents are heard before the design locks.\n\nSincerely,\nResident near ${blockLine}`,
  };
}

export function BlockWatchApp({ initialBrief }: { initialBrief: BlockWatchBrief }) {
  const reduceMotion = useReducedMotion();
  const [brief, setBrief] = useState<BlockWatchBrief>(initialBrief);
  const [addressInput, setAddressInput] = useState(
    initialBrief.address || "2205 NW Market St, Seattle, WA 98107"
  );
  const [language, setLanguage] = useState<Language>("en");
  const [mode, setMode] = useState<"cached" | "live">(initialBrief.mode ?? "cached");
  const [servedBy, setServedBy] = useState<"cached" | "live">("cached");
  const [isLoadingBrief, setIsLoadingBrief] = useState(false);

  const [selectedCategory, setSelectedCategory] = useState<string>("ALL");
  const [selectedCardId, setSelectedCardId] = useState<string>(
    initialBrief.cards[0]?.id ?? ""
  );
  const [activeTab, setActiveTab] = useState<InspectorTab>("draft");
  const [highlightedTerm, setHighlightedTerm] = useState<string | null>(null);

  const [stance, setStance] = useState<CommentStance>("concern");
  const [tone, setTone] = useState<CommentTone>("neighbor");
  const [isDraftLoading, setIsDraftLoading] = useState(false);
  const [draft, setDraft] = useState<DraftedComment>(() =>
    buildInitialDraft(
      initialBrief.cards[0],
      initialBrief.address || "2205 NW Market St, Ballard",
      "en"
    )
  );

  const inspectorRef = useRef<HTMLDivElement>(null);
  const t = UI_COPY[language];

  const selectedCard = useMemo(
    () => brief.cards.find((c) => c.id === selectedCardId) ?? brief.cards[0],
    [brief.cards, selectedCardId]
  );

  const categories = useMemo(() => {
    const unique = Array.from(
      new Set(
        brief.cards.map((c) =>
          language === "es" && c.es?.category
            ? c.es.category
            : c.category || "Civic Notice"
        )
      )
    );
    return unique;
  }, [brief.cards, language]);

  const filteredCards = useMemo(() => {
    if (selectedCategory === "ALL") return brief.cards;
    return brief.cards.filter((c) => {
      const cat =
        language === "es" && c.es?.category
          ? c.es.category
          : c.category || "Civic Notice";
      return cat === selectedCategory;
    });
  }, [brief.cards, selectedCategory, language]);

  const refreshDraft = useCallback(
    async (
      card: CivicCard,
      nextStance: CommentStance,
      nextTone: CommentTone,
      nextLanguage: Language,
      nextAddress: string,
      nextMode: "cached" | "live"
    ) => {
      setIsDraftLoading(true);
      try {
        const res = await fetch("/api/draft", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            card,
            address: nextAddress,
            stance: nextStance,
            tone: nextTone,
            language: nextLanguage,
            mode: nextMode,
          }),
        });
        if (res.ok) {
          const data = (await res.json()) as DraftedComment;
          setDraft(data);
        }
      } finally {
        setIsDraftLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    if (selectedCard) {
      refreshDraft(selectedCard, stance, tone, language, addressInput, mode);
    }
    // Intentionally sync draft when selected card, stance, tone, or language changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCard?.id, stance, tone, language]);

  const handleDecodeAddress = async (targetAddress?: string) => {
    const query = (targetAddress ?? addressInput).trim();
    if (!query) return;
    if (targetAddress) setAddressInput(targetAddress);

    setIsLoadingBrief(true);
    try {
      const res = await fetch("/api/brief", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ address: query, mode }),
      });
      if (res.ok) {
        const nextBrief = (await res.json()) as BlockWatchBrief;
        setBrief(nextBrief);
        setServedBy(nextBrief.mode ?? "cached");
        setSelectedCategory("ALL");
        if (nextBrief.cards[0]) {
          setSelectedCardId(nextBrief.cards[0].id);
          refreshDraft(nextBrief.cards[0], stance, tone, language, query, mode);
        }
      }
    } finally {
      setIsLoadingBrief(false);
    }
  };

  const scrollInspectorOnMobile = () => {
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      inspectorRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  const soonestDeadline = useMemo(() => {
    const first = brief.cards[0];
    if (!first) return null;
    return getDeadlineMeta(first.deadline, language);
  }, [brief.cards, language]);

  return (
    <div className="min-h-screen flex flex-col bg-[#F9F9F7] text-[#141413]">
      {/* Single-line 56px Top Utility Bar */}
      <header className="h-14 border-b border-[#E5E4DE] bg-white sticky top-0 z-30">
        <div className="max-w-[1280px] h-full mx-auto px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-7 h-7 rounded-[6px] bg-[#141413] flex items-center justify-center shrink-0">
              <svg
                width="14"
                height="14"
                viewBox="0 0 14 14"
                fill="none"
                aria-hidden="true"
              >
                <rect x="1.5" y="1.5" width="4.5" height="4.5" fill="#FFFFFF" />
                <rect x="8" y="1.5" width="4.5" height="4.5" fill="#9CB8EC" />
                <rect x="1.5" y="8" width="4.5" height="4.5" fill="#FFFFFF" opacity="0.55" />
                <rect x="8" y="8" width="4.5" height="4.5" fill="#FFFFFF" />
              </svg>
            </div>
            <div className="flex items-baseline gap-2.5 min-w-0">
              <span className="text-[15px] font-semibold tracking-[-0.02em] text-[#141413]">
                BlockWatch
              </span>
              <span className="hidden sm:inline text-[12.5px] text-[#84827B] truncate">
                {t.subtitle}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {/* Cached vs Live toggle */}
            <button
              type="button"
              onClick={() => setMode((m) => (m === "cached" ? "live" : "cached"))}
              className="hidden sm:inline-flex items-center gap-1.5 text-[12px] font-mono px-2.5 py-1 rounded-[5px] border border-[#E5E4DE] bg-[#F9F9F7] text-[#575652] hover:border-[#CFCDC4] transition-colors cursor-pointer"
              title="Toggle between deterministic demo fixture and live Tavily + Claude API"
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  mode === "live"
                    ? servedBy === "live"
                      ? "bg-[#2558B8]"
                      : "bg-[#C97A16]"
                    : "bg-[#2E7D32]"
                }`}
              />
              <span>
                {mode === "cached"
                  ? t.cachedMode
                  : servedBy === "live"
                    ? `${t.liveMode} · Claude + Tavily`
                    : `${t.liveMode} (fallback)`}
              </span>
            </button>

            {/* EN / ES Language Segmented Control */}
            <div
              className="inline-flex items-center rounded-[6px] border border-[#E5E4DE] bg-[#F3F2EE] p-0.5"
              role="group"
              aria-label="Language"
            >
              <Translate size={13} className="text-[#84827B] ml-1.5 mr-1" />
              <button
                type="button"
                onClick={() => {
                  setLanguage("en");
                  setSelectedCategory("ALL");
                }}
                className={`font-mono text-[11.5px] font-medium px-2 py-0.5 rounded-[4px] transition-colors cursor-pointer ${
                  language === "en"
                    ? "bg-white text-[#141413] border border-[#E5E4DE]"
                    : "text-[#6E6C66] hover:text-[#141413]"
                }`}
              >
                EN
              </button>
              <button
                type="button"
                onClick={() => {
                  setLanguage("es");
                  setSelectedCategory("ALL");
                }}
                className={`font-mono text-[11.5px] font-medium px-2 py-0.5 rounded-[4px] transition-colors cursor-pointer ${
                  language === "es"
                    ? "bg-white text-[#141413] border border-[#E5E4DE]"
                    : "text-[#6E6C66] hover:text-[#141413]"
                }`}
              >
                ES
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content Container */}
      <main className="flex-1 max-w-[1280px] w-full mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6">
        {/* Address Command Surface */}
        <section className="rounded-[10px] border border-[#E5E4DE] bg-white p-4 sm:p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleDecodeAddress();
            }}
            className="space-y-3"
          >
            <div className="flex flex-col sm:flex-row sm:items-end gap-3">
              <div className="flex-1">
                <label
                  htmlFor="address-input"
                  className="block font-mono text-[11px] uppercase tracking-[0.08em] text-[#84827B] mb-1.5"
                >
                  {t.addressLabel}
                </label>
                <div className="relative">
                  <MapPin
                    size={16}
                    className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[#84827B] pointer-events-none"
                  />
                  <input
                    id="address-input"
                    type="text"
                    value={addressInput}
                    onChange={(e) => setAddressInput(e.target.value)}
                    placeholder={t.addressPlaceholder}
                    className="w-full h-11 pl-10 pr-4 rounded-[7px] border border-[#E5E4DE] bg-[#F9F9F7] text-[14.5px] text-[#141413] placeholder:text-[#84827B] focus:bg-white focus:outline-none focus:border-[#2558B8] transition-colors"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={isLoadingBrief}
                className="h-11 px-5 rounded-[7px] bg-[#141413] text-white text-[13.5px] font-medium inline-flex items-center justify-center gap-2 hover:bg-[#2B2A28] disabled:opacity-60 transition-transform active:scale-[0.98] shrink-0 cursor-pointer"
              >
                <MagnifyingGlass size={15} weight="bold" />
                <span>{isLoadingBrief ? t.decodingBtn : t.decodeBtn}</span>
              </button>
            </div>

            {/* Quick Presets + Resolved Neighborhood Metadata */}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="font-mono text-[11px] text-[#84827B] mr-1">
                  {t.presetsLabel}
                </span>
                {ADDRESS_PRESETS.map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => handleDecodeAddress(preset)}
                    className="text-[12px] text-[#575652] hover:text-[#141413] bg-[#F3F2EE] hover:bg-[#E8E6DF] px-2.5 py-1 rounded-[5px] transition-colors cursor-pointer"
                  >
                    {preset}
                  </button>
                ))}
              </div>
            </div>
          </form>
        </section>

        {/* Neighborhood Telemetry Strip */}
        <section className="flex flex-wrap items-center justify-between gap-3 px-1">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-[13px]">
            <div className="flex items-center gap-2">
              <Buildings size={15} className="text-[#2558B8]" />
              <span className="text-[#84827B]">{t.neighborhoodLabel}:</span>
              <span className="font-semibold text-[#141413]">{brief.neighborhood}</span>
            </div>

            {brief.council_member && (
              <div className="flex items-center gap-2">
                <span className="text-[#CFCDC4]">|</span>
                <span className="text-[#84827B]">{t.representativeLabel}:</span>
                <span className="font-medium text-[#141413]">{brief.council_member}</span>
              </div>
            )}

            <div className="flex items-center gap-2">
              <span className="text-[#CFCDC4]">|</span>
              <span className="font-mono text-[12px] text-[#575652]">
                {brief.cards.length} {t.activeItems}
              </span>
            </div>

            {soonestDeadline && (
              <div className="flex items-center gap-1.5">
                <span className="text-[#CFCDC4]">|</span>
                <CalendarCheck size={14} className="text-[#944E00]" />
                <span className="text-[#84827B]">{t.nextDeadline}:</span>
                <span className="font-mono text-[12px] font-medium text-[#944E00]">
                  {soonestDeadline.formatted} ({soonestDeadline.badge})
                </span>
              </div>
            )}
          </div>

          {/* Category Filter Chips */}
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setSelectedCategory("ALL")}
              className={`text-[12.5px] font-medium px-3 py-1 rounded-[5px] border transition-colors cursor-pointer ${
                selectedCategory === "ALL"
                  ? "bg-[#141413] text-white border-[#141413]"
                  : "bg-white text-[#575652] border-[#E5E4DE] hover:border-[#CFCDC4]"
              }`}
            >
              {t.allCategories} ({brief.cards.length})
            </button>
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setSelectedCategory(cat)}
                className={`text-[12.5px] font-medium px-3 py-1 rounded-[5px] border transition-colors cursor-pointer ${
                  selectedCategory === cat
                    ? "bg-[#141413] text-white border-[#141413]"
                    : "bg-white text-[#575652] border-[#E5E4DE] hover:border-[#CFCDC4]"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </section>

        {/* 2-Column Workspace Grid */}
        <section className="grid grid-cols-1 lg:grid-cols-[minmax(0,1.35fr)_minmax(360px,0.95fr)] gap-6 items-start">
          {/* Left Column: Civic Cards */}
          <div className="space-y-4">
            {filteredCards.map((card, index) => (
              <motion.div
                key={card.id}
                initial={reduceMotion ? false : { opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{
                  duration: 0.25,
                  delay: reduceMotion ? 0 : index * 0.04,
                  ease: [0.16, 1, 0.3, 1],
                }}
              >
                <BriefCard
                  card={card}
                  language={language}
                  selected={selectedCard?.id === card.id}
                  onSelectForDraft={(c) => {
                    setSelectedCardId(c.id);
                    setActiveTab("draft");
                    setHighlightedTerm(null);
                    scrollInspectorOnMobile();
                  }}
                  onSelectForSources={(c) => {
                    setSelectedCardId(c.id);
                    setActiveTab("sources");
                    setHighlightedTerm(null);
                    scrollInspectorOnMobile();
                  }}
                  onSelectGlossaryTerm={(c, term) => {
                    setSelectedCardId(c.id);
                    setActiveTab("glossary");
                    setHighlightedTerm(term ?? null);
                    scrollInspectorOnMobile();
                  }}
                />
              </motion.div>
            ))}
          </div>

          {/* Right Column: Sticky Inspector */}
          <div ref={inspectorRef}>
            {selectedCard && (
              <InspectorRail
                card={selectedCard}
                allCards={brief.cards}
                language={language}
                activeTab={activeTab}
                onTabChange={setActiveTab}
                stance={stance}
                tone={tone}
                onStanceChange={setStance}
                onToneChange={setTone}
                draft={draft}
                onDraftChange={setDraft}
                isDraftLoading={isDraftLoading}
                highlightedTerm={highlightedTerm}
              />
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
