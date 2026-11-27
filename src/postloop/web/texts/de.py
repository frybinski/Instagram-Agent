"""Text catalog: every visible string lives here (R11). Keys under details.* / advanced.* are exempt
from the forbidden-word check."""

TEXTS: dict[str, str] = {
    "app.name": "postloop",
    "home.title": "Willkommen bei postloop",
    "home.intro": "Hier planst du deine Instagram-Beiträge, gibst sie frei und siehst, was gut ankommt.",
    "error.what.unexpected": "Etwas ist schiefgegangen.",
    "error.tried.unexpected": "Wir haben es noch einmal versucht, es hat nicht geklappt.",
    "error.todo.unexpected": "Bitte versuche es in ein paar Minuten noch einmal.",
    "error.label.what": "Was passiert ist",
    "error.label.tried": "Was wir versucht haben",
    "error.label.todo": "Was du tun kannst",
    "dev.outbox.title": "Gesendete E-Mails (nur zum Ausprobieren)",
    "dev.outbox.empty": "Noch keine E-Mails verschickt.",
    "error.details.toggle": "Technische Einzelheiten",
}


def t(key: str, **values: object) -> str:
    # A missing key raises; the catalog test checks every key used in templates (see tests).
    return TEXTS[key].format(**values)
