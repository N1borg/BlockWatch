"""Offline paths: cached demo fixture + template comment drafts (no network needed)."""
import json
from typing import Optional

from backend.config import DATA_DIR, DEMO_FIXTURE
from backend.models import Brief, Card, Draft
from backend.services.geo import Location


def demo_brief(language: str = "en") -> Brief:
    """data/ballard_demo.<lang>.json if present, else data/ballard_demo.json."""
    localized = DATA_DIR / f"ballard_demo.{language.lower()}.json"
    path = localized if localized.exists() else DEMO_FIXTURE
    raw = json.loads(path.read_text())
    return Brief(neighborhood=raw["neighborhood"], cards=raw["cards"])


_TEMPLATES = {
    "en": {
        "subject": "Public comment{ref} — {title}",
        "body": (
            "Dear {to},\n\n"
            "I am a resident of {hood} writing about {title}{ref_inline}. {whats}\n\n"
            "As a neighbor, I am concerned because {why_lc} I ask that the City carefully consider "
            "neighbors' input, share how these impacts will be addressed, and keep residents informed "
            "before any decision is made.{deadline}\n\n"
            "Thank you for your time and service.\n\n"
            "Sincerely,\n{sender}\n{hood}, Seattle"
        ),
        "deadline": " I understand the comment period ends on {d}.",
        "sender": "[Your name]",
    },
    "es": {
        "subject": "Comentario público{ref} — {title}",
        "body": (
            "Estimado/a {to}:\n\n"
            "Soy residente de {hood} y le escribo sobre {title}{ref_inline}. {whats}\n\n"
            "Como vecino/a, me preocupa porque {why_lc} Pido que la Ciudad considere cuidadosamente "
            "la opinión de los vecinos, explique cómo se atenderán estos impactos y mantenga informados "
            "a los residentes antes de tomar cualquier decisión.{deadline}\n\n"
            "Gracias por su tiempo y servicio.\n\n"
            "Atentamente,\n{sender}\n{hood}, Seattle"
        ),
        "deadline": " Entiendo que el período de comentarios termina el {d}.",
        "sender": "[Su nombre]",
    },
}


def template_draft(card: Card, loc: Location, sender_name: Optional[str], language: str = "en") -> Draft:
    t = _TEMPLATES.get(language.lower(), _TEMPLATES["en"])
    pn = card.project_number
    why = card.why_it_matters.strip()
    fields = dict(
        to=loc.council_salutation, hood=loc.neighborhood, title=card.title,
        ref=f" #{pn}" if pn else "", ref_inline=f" (project #{pn})" if pn and language == "en" else (f" (proyecto #{pn})" if pn else ""),
        whats=card.whats_happening.strip(), why_lc=(why[:1].lower() + why[1:]) if why else "",
        deadline=t["deadline"].format(d=card.deadline) if card.deadline else "",
        sender=sender_name or t["sender"],
    )
    return Draft(to_name=loc.council_member, to_email=loc.council_email,
                 subject=t["subject"].format(**fields), body=t["body"].format(**fields))
