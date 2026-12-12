import type { Language } from "@/types/brief";

export const UI_COPY: Record<
  Language,
  {
    subtitle: string;
    addressLabel: string;
    addressPlaceholder: string;
    decodeBtn: string;
    decodingBtn: string;
    cachedMode: string;
    liveMode: string;
    neighborhoodLabel: string;
    representativeLabel: string;
    activeItems: string;
    nextDeadline: string;
    allCategories: string;
    whatsHappening: string;
    whyItMatters: string;
    draftComment: string;
    sourcesLabel: string;
    glossaryLabel: string;
    tabDraft: string;
    tabSources: string;
    tabGlossary: string;
    recipientLabel: string;
    stanceLabel: string;
    toneLabel: string;
    subjectLabel: string;
    bodyLabel: string;
    copyEmail: string;
    copied: string;
    openMail: string;
    stanceConcern: string;
    stanceSupport: string;
    stanceQuestion: string;
    toneNeighbor: string;
    toneConcise: string;
    toneDetailed: string;
    glossaryIntro: string;
    sourcesIntro: string;
    allBriefSources: string;
    selectedCardSources: string;
    daysLeft: (n: number) => string;
    dueToday: string;
    pastDue: string;
    noDeadline: string;
    projectPrefix: string;
    drafting: string;
    presetsLabel: string;
  }
> = {
  en: {
    subtitle: "City Hall, decoded for your address.",
    addressLabel: "Seattle address or intersection",
    addressPlaceholder: "Enter street address (e.g. 2205 NW Market St, Ballard)",
    decodeBtn: "Decode address",
    decodingBtn: "Decoding...",
    cachedMode: "Cached demo",
    liveMode: "Live search",
    neighborhoodLabel: "Neighborhood",
    representativeLabel: "Council rep",
    activeItems: "active items",
    nextDeadline: "Next deadline",
    allCategories: "All",
    whatsHappening: "What is happening",
    whyItMatters: "Why it matters to your block",
    draftComment: "Draft comment",
    sourcesLabel: "Sources",
    glossaryLabel: "Terms",
    tabDraft: "Draft comment",
    tabSources: "Sources",
    tabGlossary: "New here?",
    recipientLabel: "To",
    stanceLabel: "Stance",
    toneLabel: "Tone",
    subjectLabel: "Subject",
    bodyLabel: "Message",
    copyEmail: "Copy email",
    copied: "Copied",
    openMail: "Open in Mail",
    stanceConcern: "Concern",
    stanceSupport: "Support",
    stanceQuestion: "Question",
    toneNeighbor: "Neighbor",
    toneConcise: "Concise",
    toneDetailed: "Detailed",
    glossaryIntro: "Plain-language translations of Seattle civic acronyms on this card.",
    sourcesIntro: "Verified municipal notices and local reporting linked to this item.",
    allBriefSources: "All brief sources",
    selectedCardSources: "Selected item",
    daysLeft: (n) => `${n}d left`,
    dueToday: "Due today",
    pastDue: "Closed",
    noDeadline: "Ongoing",
    projectPrefix: "ID",
    drafting: "Updating draft...",
    presetsLabel: "Try:",
  },
  es: {
    subtitle: "El Ayuntamiento, explicado para tu dirección.",
    addressLabel: "Dirección o intersección en Seattle",
    addressPlaceholder: "Ingresa tu dirección (ej. 2205 NW Market St, Ballard)",
    decodeBtn: "Analizar dirección",
    decodingBtn: "Analizando...",
    cachedMode: "Demo en caché",
    liveMode: "Búsqueda en vivo",
    neighborhoodLabel: "Vecindario",
    representativeLabel: "Representante",
    activeItems: "temas activos",
    nextDeadline: "Próximo cierre",
    allCategories: "Todos",
    whatsHappening: "Qué está pasando",
    whyItMatters: "Por qué importa en tu cuadra",
    draftComment: "Redactar comentario",
    sourcesLabel: "Fuentes",
    glossaryLabel: "Glosario",
    tabDraft: "Redactar",
    tabSources: "Fuentes",
    tabGlossary: "¿Nuevo aquí?",
    recipientLabel: "Para",
    stanceLabel: "Postura",
    toneLabel: "Tono",
    subjectLabel: "Asunto",
    bodyLabel: "Mensaje",
    copyEmail: "Copiar correo",
    copied: "Copiado",
    openMail: "Abrir en Correo",
    stanceConcern: "Preocupación",
    stanceSupport: "Apoyo",
    stanceQuestion: "Pregunta",
    toneNeighbor: "Vecino",
    toneConcise: "Breve",
    toneDetailed: "Detallado",
    glossaryIntro: "Explicaciones simples de términos municipales de Seattle en esta tarjeta.",
    sourcesIntro: "Avisos oficiales y cobertura local vinculados a este proyecto.",
    allBriefSources: "Todas las fuentes",
    selectedCardSources: "Tarjeta actual",
    daysLeft: (n) => `Faltan ${n}d`,
    dueToday: "Cierra hoy",
    pastDue: "Cerrado",
    noDeadline: "Continuo",
    projectPrefix: "ID",
    drafting: "Actualizando borrador...",
    presetsLabel: "Probar:",
  },
};

export function getDeadlineMeta(
  deadline: string,
  lang: Language,
  referenceIso = "2026-12-12"
): { formatted: string; badge: string; urgent: boolean } {
  const copy = UI_COPY[lang];
  const parsed = new Date(`${deadline}T12:00:00`);
  if (Number.isNaN(parsed.getTime())) {
    return { formatted: deadline, badge: copy.noDeadline, urgent: false };
  }

  const ref = new Date(`${referenceIso}T12:00:00`);
  const diffDays = Math.round((parsed.getTime() - ref.getTime()) / (1000 * 60 * 60 * 24));
  const formatted = parsed.toLocaleDateString(lang === "es" ? "es-US" : "en-US", {
    month: "short",
    day: "numeric",
  });

  if (diffDays < 0) {
    return { formatted, badge: copy.pastDue, urgent: false };
  }
  if (diffDays === 0) {
    return { formatted, badge: copy.dueToday, urgent: true };
  }
  return {
    formatted,
    badge: copy.daysLeft(diffDays),
    urgent: diffDays <= 10,
  };
}
