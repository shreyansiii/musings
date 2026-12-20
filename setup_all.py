import re, shutil, subprocess, sys
from pathlib import Path

APP = Path("content")
WEB = Path("../musings-web")
if not (APP / "models.py").exists():
    sys.exit(r"Run this from E:\musings\musings (the folder with manage.py).")
if not WEB.exists():
    sys.exit(r"Can't find E:\musings\musings-web next to this folder.")


def rd(p): return Path(p).read_text(encoding="utf-8")
def wr(p, t): Path(p).write_text(t, encoding="utf-8")


def append_once(name, marker, text):
    p = APP / name
    src = rd(p)
    if marker in src:
        print(f"  {name}: already done")
        return
    shutil.copy(p, str(p) + ".bak")
    wr(p, src.rstrip() + "\n\n" + text)
    print(f"  {name}: updated")


print("BACKEND")
append_once("models.py", "class Series(", r'''
# =====================  SERIES + HOT PICKS  =====================
class Series(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=130, unique=True, blank=True)
    description = models.TextField(blank=True)
    cover_image = models.ImageField(upload_to="series/", blank=True, null=True)
    order = models.PositiveIntegerField(default=0, help_text="Lower shows first (1, 2, 3...)")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name_plural = "Series"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class SeriesItem(models.Model):
    series = models.ForeignKey(Series, on_delete=models.CASCADE, related_name="items")
    piece = models.ForeignKey(ContentPiece, on_delete=models.CASCADE, related_name="series_items")
    order = models.PositiveIntegerField(default=0, help_text="Position inside the series")

    class Meta:
        ordering = ["order", "id"]
        unique_together = ("series", "piece")

    def __str__(self):
        return f"{self.series.name} #{self.order}: {self.piece.title}"


class HotPick(models.Model):
    """Either a whole series OR a single piece (article/video/audio/etc)."""
    series = models.ForeignKey(Series, on_delete=models.CASCADE, null=True, blank=True, related_name="hot_picks")
    piece = models.ForeignKey(ContentPiece, on_delete=models.CASCADE, null=True, blank=True, related_name="hot_picks")
    order = models.PositiveIntegerField(default=0, help_text="Lower shows first")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def clean(self):
        from django.core.exceptions import ValidationError
        if bool(self.series_id) == bool(self.piece_id):
            raise ValidationError("Choose either a series or a piece, not both and not neither.")

    def __str__(self):
        return f"Hot pick #{self.order}: {self.series or self.piece}"
''')

append_once("admin.py", "class SeriesAdmin", r'''
# =====================  SERIES + HOT PICKS  =====================
from .models import Series, SeriesItem, HotPick


class SeriesItemInline(admin.TabularInline):
    model = SeriesItem
    extra = 1


@admin.register(Series)
class SeriesAdmin(admin.ModelAdmin):
    list_display = ("name", "order", "is_active", "article_count")
    list_editable = ("order", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [SeriesItemInline]

    def article_count(self, obj):
        return obj.items.count()


@admin.register(HotPick)
class HotPickAdmin(admin.ModelAdmin):
    list_display = ("__str__", "order", "is_active")
    list_editable = ("order", "is_active")
''')

append_once("serializers.py", "class SeriesSerializer", r'''
# =====================  SERIES + HOT PICKS  =====================
from .models import Series, HotPick


class SeriesBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Series
        fields = ["id", "name", "slug", "description", "cover_image"]


class SeriesSerializer(SeriesBriefSerializer):
    pieces = serializers.SerializerMethodField()
    count = serializers.SerializerMethodField()

    class Meta(SeriesBriefSerializer.Meta):
        fields = SeriesBriefSerializer.Meta.fields + ["order", "count", "pieces"]

    def _published(self, obj):
        return [i.piece for i in obj.items.all() if i.piece.status == "published"]

    def get_pieces(self, obj):
        return ContentPieceListSerializer(self._published(obj), many=True, context=self.context).data

    def get_count(self, obj):
        return len(self._published(obj))


class HotPickSerializer(serializers.ModelSerializer):
    kind = serializers.SerializerMethodField()
    series = SeriesBriefSerializer(read_only=True)
    piece = ContentPieceListSerializer(read_only=True)

    class Meta:
        model = HotPick
        fields = ["id", "order", "kind", "series", "piece"]

    def get_kind(self, obj):
        return "series" if obj.series_id else "piece"
''')

append_once("views.py", "class SeriesViewSet", r'''
# =====================  SERIES + HOT PICKS  =====================
from django.db.models import Prefetch
from .models import Series, SeriesItem, HotPick
from .serializers import SeriesSerializer, HotPickSerializer


class SeriesViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SeriesSerializer
    lookup_field = "slug"
    pagination_class = None

    def get_queryset(self):
        items = SeriesItem.objects.select_related(
            "piece", "piece__author", "piece__genre"
        ).order_by("order", "id")
        return (Series.objects.filter(is_active=True)
                .prefetch_related(Prefetch("items", queryset=items))
                .order_by("order", "id"))


class HotPickViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = HotPickSerializer
    pagination_class = None

    def get_queryset(self):
        return (HotPick.objects.filter(is_active=True)
                .filter(Q(piece__isnull=True) | Q(piece__status="published"))
                .filter(Q(series__isnull=True) | Q(series__is_active=True))
                .select_related("series", "piece", "piece__author", "piece__genre")
                .order_by("order", "id"))
''')

# seed command
cmd_dir = APP / "management" / "commands"
cmd_dir.mkdir(parents=True, exist_ok=True)
(APP / "management" / "__init__.py").touch()
(cmd_dir / "__init__.py").touch()
wr(cmd_dir / "seed_series.py", r'''import re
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
''')
print("  seed_series command: written")

# routes (also repairs urls.py if the earlier script damaged it)
urls = APP / "urls.py"
src = rd(urls)
if "SeriesViewSet" in src and "\\n" in src:
    src = src.replace("\\n", "\n")
    wr(urls, src)
    print("  urls.py: repaired")
if "SeriesViewSet" not in src:
    shutil.copy(urls, str(urls) + ".bak")
    lines = src.split("\n")
    idx = [i for i, l in enumerate(lines) if "router.register(" in l]
    if idx:
        lines[idx[-1] + 1:idx[-1] + 1] = [
            'router.register(r"series", SeriesViewSet, basename="series")',
            'router.register(r"hot-picks", HotPickViewSet, basename="hot-pick")',
        ]
        wr(urls, "from .views import SeriesViewSet, HotPickViewSet\n" + "\n".join(lines))
        print("  urls.py: routes added")
    else:
        print("  !! no router.register found in content/urls.py, tell Claude")
else:
    print("  urls.py: already done")

py = sys.executable
subprocess.check_call([py, "manage.py", "makemigrations", "content"])
subprocess.check_call([py, "manage.py", "migrate"])
subprocess.check_call([py, "manage.py", "seed_series"])

print("\nFRONTEND")
api_ts = WEB / "lib" / "api.ts"
env_name, fallback = "NEXT_PUBLIC_API_URL", "http://localhost:8000/api"
if api_ts.exists():
    a = rd(api_ts)
    m = re.search(r"process\.env\.(\w+)", a)
    if m:
        env_name = m.group(1)
    m = re.search(r"process\.env\.\w+\s*(?:\|\||\?\?)\s*[\"']([^\"']+)[\"']", a)
    if m:
        fallback = m.group(1)
print(f"  API base: {env_name} (fallback {fallback})")

wr(WEB / "lib" / "seriesApi.ts", '''import type { ContentPiece } from "@/lib/api";

const API = process.env.%s ?? "%s";

export type Series = {
  id: number;
  name: string;
  slug: string;
  description: string;
  cover_image: string | null;
  order: number;
  count: number;
  pieces: ContentPiece[];
};

export type HotPick = {
  id: number;
  order: number;
  kind: "series" | "piece";
  series: Omit<Series, "pieces" | "count" | "order"> | null;
  piece: ContentPiece | null;
};

export const SERIES_COLORS = ["var(--pink)", "var(--green)", "var(--blue)", "#5b21b6"];
export const colorFor = (i: number) => SERIES_COLORS[i %% SERIES_COLORS.length];

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${API}${path}`, { next: { revalidate: 60 } });
  if (!res.ok) throw new Error(`${path} failed: ${res.status}`);
  return res.json();
}

export const getSeries = () => get<Series[]>("/series/");
export const getHotPicks = () => get<HotPick[]>("/hot-picks/");

export const seriesForSlug = (all: Series[], slug: string): Series | null =>
  all.find((s) => s.pieces.some((p) => p.slug === slug)) ?? null;
''' % (env_name, fallback))
print("  lib/seriesApi.ts: written (old lib/series.ts left untouched)")

page = WEB / "app" / "piece" / "[slug]" / "page.tsx"
ps = rd(page)
if "seriesApi" in ps:
    print("  piece page: already done")
else:
    shutil.copy(page, str(page) + ".bak")
    ps = ps.replace('import { piecesFor, seriesOf } from "@/lib/series";',
                    'import { getSeries, seriesForSlug } from "@/lib/seriesApi";')
    new_block = '''let seriesParts: SeriesPart[] = [];
  try {
    const series = seriesForSlug(await getSeries(), piece.slug);
    seriesParts = (series?.pieces ?? []).map((p) => ({
      id: p.id,
      slug: p.slug,
      title: p.title,
      subtitle: p.subtitle,
    }));
  } catch {
    seriesParts = [];
  }
'''
    ps, n = re.subn(r"let seriesParts: SeriesPart\[\] = \[\];.*?seriesParts = \[\];\n    \}\n  \}\n",
                    lambda _: new_block, ps, flags=re.S)
    wr(page, ps)
    print("  piece page: updated" if n else "  !! piece page block not found, tell Claude")

print("\nFiles on the frontend that still use the OLD hardcoded series (send these to Claude):")
for f in list(WEB.glob("app/**/*.tsx")) + list(WEB.glob("components/**/*.tsx")):
    if "node_modules" in str(f):
        continue
    t = rd(f)
    if re.search(r"from [\"']@/lib/series[\"']", t):
        print("  ", f.relative_to(WEB))
print("\nDONE.")