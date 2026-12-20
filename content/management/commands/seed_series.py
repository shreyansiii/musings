import re
from django.core.management.base import BaseCommand
from content.models import ContentPiece, Series, SeriesItem

ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}

SERIES = [
    ("WORLD THROUGH COLOURS, OR NONE?",
     "A series of perspectives & perception. Two photographers, one who shoots black-and-white analogue and one who finds joy in vivid colour, on how differently (or similarly) they see the world.",
     {"match": "world through colours"}),
    ("THE SHAPE OF MEDITATION",
     "A series exploring healing through sound's absence, vibration & noise. Perspectives from a noise artist, a sound healing practitioner and a monk-mindset.",
     {"match": "shape of meditation"}),
    ("STORIES, THE STORY WAY!",
     "A series exploring visual storytelling. Different visual artists on how they see, perceive and interpret the world.",
     {"match": "stories, the story way"}),
    ("WORLD THROUGH SOUND",
     "A two-part conversation with Drew Sewell, the Bristol sound recordist behind National Geographic's wildlife epics.",
     {"match": "world through sound", "titleContains": "world through sound", "slugContains": "world-through-sound"}),
]


def part_number(text):
    m = re.search(r"[(\[]\s*(\d+|[ivx]+)\b", text or "", re.I)
    if not m:
        return 999
    raw = m.group(1).lower()
    return int(raw) if raw.isdigit() else ROMAN.get(raw, 999)


def order_of(p):
    n = part_number(p.subtitle)
    return n if n < 999 else part_number(p.title)


def belongs(rule, p):
    return (
        rule["match"] in (p.subtitle or "").lower()
        or ("titleContains" in rule and rule["titleContains"] in (p.title or "").lower())
        or ("slugContains" in rule and rule["slugContains"] in p.slug.lower())
    )


class Command(BaseCommand):
    help = "Create the 4 series in the database from the old hardcoded list"

    def handle(self, *args, **opts):
        pieces = list(ContentPiece.objects.all())
        for i, (name, blurb, rule) in enumerate(SERIES, start=1):
            s, _ = Series.objects.get_or_create(name=name, defaults={"description": blurb, "order": i})
            mine = sorted([p for p in pieces if belongs(rule, p)], key=order_of)
            for n, p in enumerate(mine, start=1):
                SeriesItem.objects.get_or_create(series=s, piece=p, defaults={"order": n})
            self.stdout.write(f"{name}: {len(mine)} article(s)")
