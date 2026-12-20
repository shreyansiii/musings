import re, shutil, sys
from pathlib import Path

WEB = Path("../musings-web")
f = WEB / "components" / "home" / "MuseGrid.tsx"
if not f.exists():
    sys.exit(r"Run this from E:\musings\musings, with musings-web next to it.")

if not (WEB / "lib" / "actionLabel.ts").exists():
    sys.exit("lib/actionLabel.ts is missing. Run patch_labels.py first.")

src = f.read_text(encoding="utf-8")
if "actionLabel" in src:
    sys.exit("MuseGrid.tsx: already done")

target = 'Read <span className="mz-arrow"'
pos = src.find(target)
if pos < 0:
    sys.exit("!! Could not find the Read label in MuseGrid.tsx, tell Claude")

# find the variable of the .map((x) => ...) that this card is inside
maps = list(re.finditer(r"\.map\(\s*\(?\s*(\w+)", src[:pos]))
if not maps:
    sys.exit("!! Could not find the card variable, tell Claude")
var = maps[-1].group(1)
if f"{var}.content_type" not in src and f"{var}.slug" not in src:
    sys.exit(f"!! Guessed variable '{var}' does not look like a piece, tell Claude")
print("card variable:", var)

shutil.copy(f, str(f) + ".bak8")
src = src.replace(target, '{actionLabel(%s.content_type)} <span className="mz-arrow"' % var, 1)

# add the import after the last import statement
imports = list(re.finditer(r'^import[\s\S]*?from\s+["\'][^"\']+["\'];?[ \t]*$', src, re.M))
line = 'import { actionLabel } from "@/lib/actionLabel";'
if imports:
    end = imports[-1].end()
    src = src[:end] + "\n" + line + src[end:]
else:
    src = line + "\n" + src

f.write_text(src, encoding="utf-8")
print("MuseGrid.tsx: updated\nDONE")