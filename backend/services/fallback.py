"""Offline paths: cached demo fixture + template comment drafts (no network needed)."""
import json
from typing import Optional

from backend.config import DATA_DIR, DEMO_FIXTURE
from backend.models import NO_DEADLINE, NO_PROJECT, Brief, Card, Draft
from backend.services.geo import Location


def demo_brief(language: str = "en") -> Brief:
    """The team's cached fixture (data/ballard_demo.json). Spanish is inline in each card's `es`."""
    localized = DATA_DIR / f"ballard_demo.{language.lower()}.json"
    path = localized if localized.exists() else DEMO_FIXTURE
    raw = json.loads(path.read_text())
    return Brief(neighborhood=raw["neighborhood"], cards=raw["cards"])


_TEMPLATES = {
    "en": {
        "subject": "Public comment{ref} — {title}",
        "body": "Dear {to},\n\nI live in {hood} and am writing about {title}{ref_inline}. {whats}\n\n{stance}{deadline}\n\n"
                "Thank you for your time.\n\nSincerely,\n{sender}\n{hood}, Seattle",
        "stance": {
            "concern": "I am concerned because {why_lc} Please consider neighbors' input, explain how these impacts will be "
                       "addressed, and keep residents informed before a decision is made.",
            "support": "I support this because {why_lc} Please move it forward while keeping sidewalks safe and residents informed.",
            "question": "I have questions: {why_lc} Please share a public answer on how impacts on nearby residents will be handled.",
        },
        "deadline": " The deadline is {d}.",
        "sender": "[Your name]",
        "councilmember": "Councilmember {name}",
    },
    "es": {
        "subject": "Comentario público{ref} — {title}",
        "body": "Estimado/a {to}:\n\nVivo en {hood} y le escribo sobre {title}{ref_inline}. {whats}\n\n{stance}{deadline}\n\n"
                "Gracias por su tiempo.\n\nAtentamente,\n{sender}\n{hood}, Seattle",
        "stance": {
            "concern": "Me preocupa porque {why_lc} Pido que se considere la opinión de los vecinos, se explique cómo se "
                       "atenderán estos impactos y se mantenga informados a los residentes antes de decidir.",
            "support": "Apoyo este proyecto porque {why_lc} Pido que avance manteniendo aceras seguras e informando a los vecinos.",
            "question": "Tengo preguntas: {why_lc} Pido una respuesta pública sobre cómo se atenderán los impactos para los vecinos.",
        },
        "deadline": " La fecha límite es el {d}.",
        "sender": "[Su nombre]",
        "councilmember": "concejal/a {name}",
    },
}
_AGENCIES = {"soundtransit.org": "Sound Transit project team", "kingcounty.gov": "King County project team"}


def _salutation(to_name: str, to_email: str, t: dict) -> str:
    """'District 6 — Dan Strauss' -> 'Councilmember Dan Strauss'; agency inboxes get the agency's name."""
    for domain, team in _AGENCIES.items():
        if to_email.lower().endswith(domain):
            return team
    if to_name.startswith("District ") and " — " in to_name:
        return t["councilmember"].format(name=to_name.split(" — ", 1)[1])
    return to_name


def template_draft(card: Card, loc: Location, sender_name: Optional[str], language: str = "en",
                   stance: str = "concern") -> Draft:
    from backend.services.claude import recipient  # local import: avoid a cycle

    t = _TEMPLATES.get(language.lower(), _TEMPLATES["en"])
    to_name, to_email = recipient(card, loc)
    pn = card.project_number if card.project_number not in ("", NO_PROJECT) else None
    if language.lower() == "es" and card.es:
        card = card.model_copy(update={k: v for k, v in card.es.model_dump().items() if v and k != "category"})
    why = card.why_it_matters.strip()
    fields = dict(
        to=_salutation(to_name, to_email, t),
        hood=loc.neighborhood, title=card.title,
        ref=f" #{pn}" if pn else "", ref_inline=f" (project #{pn})" if pn and language == "en" else (f" (proyecto #{pn})" if pn else ""),
        whats=card.whats_happening.strip(), why_lc=(why[:1].lower() + why[1:]) if why else "",
        deadline=t["deadline"].format(d=card.deadline) if card.deadline and card.deadline != NO_DEADLINE else "",
        sender=sender_name or t["sender"],
    )
    fields["stance"] = t["stance"].get(stance, t["stance"]["concern"]).format(**fields)
    return Draft(to_name=to_name, to_email=to_email,
                 subject=t["subject"].format(**fields), body=t["body"].format(**fields))
