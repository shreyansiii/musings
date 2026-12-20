import re, shutil, subprocess, sys
from pathlib import Path

APP = Path("content")
WEB = Path("../musings-web")
if not (APP / "models.py").exists() or not WEB.exists():
    sys.exit(r"Run this from E:\musings\musings, with musings-web next to it.")


def rd(p): return Path(p).read_text(encoding="utf-8")
def wr(p, t): Path(p).write_text(t, encoding="utf-8")
def bak(p): shutil.copy(p, str(p) + ".bak6")


print("BACKEND")
m = APP / "models.py"
src = rd(m)
if "latitude = models.FloatField" in src:
    print("  models.py: already done")
else:
    note_re = r'(    note = models\.CharField\([^\n]*\)\n)'
    save_old = '    def __str__(self):\n        return f"Hot pick #{self.order}: {self.series or self.piece}"'
    if not re.search(note_re, src) or save_old not in src:
        print("  !! models.py: HotPick not found, tell Claude")
    else:
        bak(m)
        src = re.sub(
            note_re,
            lambda mm: mm.group(1)
            + '    latitude = models.FloatField(null=True, blank=True, help_text="Auto-filled from city and country when left blank")\n'
            + '    longitude = models.FloatField(null=True, blank=True, help_text="Auto-filled from city and country when left blank")\n',
            src, count=1)
        src = src.replace(save_old, '''    def save(self, *args, **kwargs):
        if self.city and (self.latitude is None or self.longitude is None):
            try:
                hit = _geocode(self.city, self.country)
                if hit:
                    self.latitude, self.longitude = hit
            except Exception:
                pass  # never block saving because the lookup failed
        super().save(*args, **kwargs)

''' + save_old, 1)
        src = src.replace("class HotPick(models.Model):", '''def _geocode(city, country):
    import json, urllib.parse, urllib.request
    q = urllib.parse.urlencode({"q": f"{city}, {country}", "format": "json", "limit": 1})
    req = urllib.request.Request(
        "https://nominatim.openstreetmap.org/search?" + q,
        headers={"User-Agent": "musings-magazine/1.0"},
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        data = json.load(r)
    return (float(data[0]["lat"]), float(data[0]["lon"])) if data else None


class HotPick(models.Model):''', 1)
        wr(m, src)
        print("  models.py: updated")

s = APP / "serializers.py"
src = rd(s)
if '"latitude"' in src:
    print("  serializers.py: already done")
else:
    bak(s)
    src, n = re.subn(r'fields = \["id", "order", "kind"[^\]]*\]',
                     'fields = ["id", "order", "kind", "city", "country", "brand", "note", "latitude", "longitude", "series", "piece"]',
                     src, count=1)
    wr(s, src)
    print("  serializers.py: updated" if n else "  !! serializers.py: HotPick fields not found, tell Claude")

py = sys.executable
subprocess.check_call([py, "manage.py", "makemigrations", "content"])
subprocess.check_call([py, "manage.py", "migrate"])

print("\nFRONTEND")
sa = WEB / "lib" / "seriesApi.ts"
src = rd(sa)
if "latitude" in src:
    print("  lib/seriesApi.ts: already done")
else:
    bak(sa)
    src = src.replace("  note: string;\n", "  note: string;\n  latitude: number | null;\n  longitude: number | null;\n", 1)
    wr(sa, src)
    print("  lib/seriesApi.ts: updated")

hp = WEB / "components" / "home" / "HotPicks.tsx"
src = rd(hp)
if "lat?: number" in src:
    print("  HotPicks.tsx: already done")
else:
    bak(hp)
    checks = []
    a = 'type PickInfo = { brand?: string; place: string; title?: string; note?: string };'
    checks.append(a in src)
    src = src.replace(a, 'type PickInfo = { brand?: string; place: string; title?: string; note?: string; lat?: number | null; lon?: number | null };', 1)

    a = 'function locate(place: string, i: number, n: number) {\n  const p = place.toLowerCase();'
    checks.append(a in src)
    src = src.replace(a, '''function locate(place: string, i: number, n: number, lat?: number | null, lon?: number | null) {
  if (lat != null && lon != null) {
    return {
      x: clamp((lon + 180) / 360, 0.03, 0.97),
      y: clamp((LAT_TOP - lat) / LAT_SPAN, 0.05, 0.95),
    };
  }
  const p = place.toLowerCase();''', 1)

    a = 'pick: { place, brand: h.brand || undefined, note: h.note || undefined, title },'
    checks.append(a in src)
    src = src.replace(a, 'pick: { place, brand: h.brand || undefined, note: h.note || undefined, title, lat: h.latitude, lon: h.longitude },', 1)

    a = 'const pts = cards.map((c, i) => locate(c.pick.place, i, n));'
    checks.append(a in src)
    src = src.replace(a, 'const pts = cards.map((c, i) => locate(c.pick.place, i, n, c.pick.lat, c.pick.lon));', 1)

    wr(hp, src)
    print("  HotPicks.tsx:", "updated" if all(checks) else f"!! some spots not found {checks}, tell Claude")

print("\nDONE")