import re, shutil, subprocess, sys
from pathlib import Path

APP = Path("content")
WEB = Path("../musings-web")
if not (APP / "models.py").exists() or not WEB.exists():
    sys.exit(r"Run this from E:\musings\musings, with musings-web next to it.")


def rd(p): return Path(p).read_text(encoding="utf-8")
def wr(p, t): Path(p).write_text(t, encoding="utf-8")
def bak(p): shutil.copy(p, str(p) + ".bak4")


print("BACKEND")
# ---- models: city, country, brand, note ----
m = APP / "models.py"
src = rd(m)
anchor = 'piece = models.ForeignKey(ContentPiece, on_delete=models.CASCADE, null=True, blank=True, related_name="hot_picks")'
if anchor not in src:
    print("  !! models.py: HotPick not found, tell Claude")
else:
    add = ""
    if "city = models.CharField" not in src:
        add += ('\n    city = models.CharField(max_length=80, blank=True, help_text="Big text on the left, e.g. Mumbai")'
                '\n    country = models.CharField(max_length=80, blank=True, help_text="Small text under the city, e.g. India")')
    if "brand = models.CharField" not in src:
        add += ('\n    brand = models.CharField(max_length=80, blank=True, help_text="Small label above the title, e.g. National Geographic")'
                '\n    note = models.CharField(max_length=250, blank=True, help_text="Pink line under the title")')
    if add:
        bak(m)
        wr(m, src.replace(anchor, anchor + add, 1))
        print("  models.py: updated")
    else:
        print("  models.py: already done")

# ---- serializer fields ----
s = APP / "serializers.py"
src = rd(s)
new_fields = 'fields = ["id", "order", "kind", "city", "country", "brand", "note", "series", "piece"]'
if new_fields in src:
    print("  serializers.py: already done")
else:
    bak(s)
    src, n = re.subn(r'fields = \["id", "order", "kind"[^\]]*\]', new_fields, src, count=1)
    wr(s, src)
    print("  serializers.py: updated" if n else "  !! serializers.py: HotPick fields not found, tell Claude")

# ---- admin ----
a = APP / "admin.py"
src = rd(a)
if '"brand"' in src:
    print("  admin.py: already done")
else:
    bak(a)
    src, n = re.subn(r'(class HotPickAdmin\(admin\.ModelAdmin\):\n)(.*?)(\n\n|\Z)',
                     lambda mm: mm.group(1)
                     + '    list_display = ("__str__", "city", "country", "brand", "order", "is_active")\n'
                     + '    list_editable = ("order", "is_active")\n'
                     + '    ordering = ("order", "id")' + mm.group(3),
                     src, count=1, flags=re.S)
    wr(a, src)
    print("  admin.py: updated" if n else "  !! admin.py: HotPickAdmin not found, tell Claude")

# ---- seed command for your current 3 hot picks ----
cmd = APP / "management" / "commands"
cmd.mkdir(parents=True, exist_ok=True)
(APP / "management" / "__init__.py").touch()
(cmd / "__init__.py").touch()
wr(cmd / "seed_hotpicks.py", r'''from django.core.management.base import BaseCommand
from django.db.models import Q
from content.models import ContentPiece, Series, HotPick


class Command(BaseCommand):
    help = "Create the 3 current hot picks (Bristol, New Delhi, Mumbai)"

    def handle(self, *args, **opts):
        def piece(regex):
            return (ContentPiece.objects.filter(status="published")
                    .filter(Q(title__iregex=regex) | Q(subtitle__iregex=regex) | Q(slug__iregex=regex))
                    .order_by("-published_at").first())

        plan = [
            dict(order=1, city="Bristol", country="United Kingdom", brand="National Geographic",
                 series=Series.objects.filter(name__icontains="world through sound").first()),
            dict(order=2, city="New Delhi", country="India", brand="POPxo", piece=piece(r"popxo|pop\s*xo")),
            dict(order=3, city="Mumbai", country="India",
                 note="Prateek Kuhad's Cold/Mess \u00b7 Ritviz's Liggi \u00b7 Sage \u00b7 & more",
                 piece=piece(r"aditya\s+v[ae]rma")),
        ]
        for p in plan:
            target = p.get("series") or p.get("piece")
            if not target:
                self.stdout.write(f"NOT FOUND: {p['city']} (add it by hand in admin)")
                continue
            key = {"series": target} if "series" in p else {"piece": target}
            if HotPick.objects.filter(**key).exists():
                self.stdout.write(f"exists: {p['city']}")
                continue
            data = {k: v for k, v in p.items() if k not in ("series", "piece")}
            HotPick.objects.create(**key, **data)
            self.stdout.write(f"created: {p['city']} -> {target}")
''')
print("  seed_hotpicks command: written")

py = sys.executable
subprocess.check_call([py, "manage.py", "makemigrations", "content"])
subprocess.check_call([py, "manage.py", "migrate"])

print("\nFRONTEND")
# ---- seriesApi.ts types ----
sa = WEB / "lib" / "seriesApi.ts"
src = rd(sa)
if "brand: string" in src:
    print("  lib/seriesApi.ts: already done")
else:
    bak(sa)
    src = src.replace('  kind: "series" | "piece";\n',
                      '  kind: "series" | "piece";\n  city: string;\n  country: string;\n  brand: string;\n  note: string;\n', 1)
    wr(sa, src)
    print("  lib/seriesApi.ts: updated")

# ---- HotPicks.tsx ----
hp = WEB / "components" / "home" / "HotPicks.tsx"
src = rd(hp)
if "getHotPicks" in src:
    print("  HotPicks.tsx: already done")
else:
    bak(hp)
    src = src.replace('import { HOT_PICKS, HotPick } from "@/lib/hotPicks";',
                      'import { HOT_PICKS } from "@/lib/hotPicks";\nimport { getHotPicks, getSeries } from "@/lib/seriesApi";', 1)
    src = src.replace(
        'type Card = { key: string; pick: HotPick; parts: ContentPiece[]; title: string };',
        'type PickInfo = { brand?: string; place: string; title?: string; note?: string };\n'
        'type Card = { key: string; pick: PickInfo; parts: ContentPiece[]; title: string };', 1)

    new_block = r'''  const [apiCards, setApiCards] = useState<Card[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let off = false;
    Promise.all([getHotPicks(), getSeries()])
      .then(([picks, series]) => {
        if (off) return;
        const out: Card[] = [];
        picks.forEach((h) => {
          const place = [h.city, h.country].filter(Boolean).join(", ");
          let parts: ContentPiece[] = [];
          let title = "";
          if (h.kind === "series" && h.series) {
            const full = series.find((s) => s.slug === h.series!.slug);
            parts = full?.pieces ?? [];
            title = h.series.name;
          } else if (h.piece) {
            parts = [h.piece];
            title = h.piece.title;
          }
          if (!parts.length) return;
          out.push({
            key: String(h.id),
            pick: { place, brand: h.brand || undefined, note: h.note || undefined, title },
            parts,
            title,
          });
        });
        setApiCards(out);
      })
      .catch(() => { if (!off) setFailed(true); });
    return () => { off = true; };
  }, []);

  // old hardcoded list, used only if the API cannot be reached
  const legacy: Card[] = [];
  if (failed) {
    HOT_PICKS.forEach((h, i) => {
      const parts = sortParts(pieces.filter((p) => h.match.test(pieceText(p))));
      if (!parts.length) return;
      const info = seriesOf(parts[0]);
      const title = h.title ?? (parts.length > 1 && info ? shortName(info.name) : parts[0].title);
      legacy.push({ key: String(i), pick: h, parts, title });
    });
  }
  const cards: Card[] = apiCards ?? legacy;
'''
    src, n = re.subn(
        r'  const cards: Card\[\] = \[\];\n  HOT_PICKS\.forEach.*?cards\.push\(\{ key: String\(i\), pick: h, parts, title \}\);\n  \}\);\n',
        lambda _: new_block, src, count=1, flags=re.S)
    wr(hp, src)
    print("  HotPicks.tsx: updated" if n else "  !! HotPicks.tsx: card block not found, tell Claude")

print("\nDONE")