import shutil, subprocess, sys
from pathlib import Path

APP = Path("content")
if not (APP / "models.py").exists():
    sys.exit(r"Run this from E:\musings\musings (the folder with manage.py).")


def patch(name, old, new, marker):
    p = APP / name
    src = p.read_text(encoding="utf-8")
    if marker in src:
        print(f"  {name}: already done")
        return
    if old not in src:
        print(f"  !! {name}: could not find the spot to edit, tell Claude")
        return
    shutil.copy(p, str(p) + ".bak3")
    p.write_text(src.replace(old, new, 1), encoding="utf-8")
    print(f"  {name}: updated")


patch(
    "models.py",
    'piece = models.ForeignKey(ContentPiece, on_delete=models.CASCADE, null=True, blank=True, related_name="hot_picks")',
    'piece = models.ForeignKey(ContentPiece, on_delete=models.CASCADE, null=True, blank=True, related_name="hot_picks")\n'
    '    city = models.CharField(max_length=80, blank=True, help_text="Big text on the left, e.g. Mumbai")\n'
    '    country = models.CharField(max_length=80, blank=True, help_text="Small text under the city, e.g. India")',
    "help_text=\"Big text on the left",
)

patch(
    "admin.py",
    'list_display = ("__str__", "order", "is_active")\n    list_editable = ("order", "is_active")',
    'list_display = ("__str__", "city", "country", "order", "is_active")\n'
    '    list_editable = ("order", "is_active")\n'
    '    ordering = ("order", "id")',
    '"city", "country", "order"',
)

patch(
    "serializers.py",
    'fields = ["id", "order", "kind", "series", "piece"]',
    'fields = ["id", "order", "kind", "city", "country", "series", "piece"]',
    '"kind", "city"',
)

py = sys.executable
subprocess.check_call([py, "manage.py", "makemigrations", "content"])
subprocess.check_call([py, "manage.py", "migrate"])
print("DONE")