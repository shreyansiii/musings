import shutil, sys
from pathlib import Path

WEB = Path("../musings-web")
if not WEB.exists():
    sys.exit(r"Run this from E:\musings\musings, with musings-web next to it.")


def rd(p): return Path(p).read_text(encoding="utf-8")
def wr(p, t): Path(p).write_text(t, encoding="utf-8")


# shared helper
wr(WEB / "lib" / "actionLabel.ts", '''// Button text for a piece, based on what kind of content it is
export function actionLabel(contentType?: string | null): string {
  switch ((contentType ?? "").toLowerCase()) {
    case "video":
      return "Watch";
    case "photo_essay":
      return "View";
    case "audio":
      return "Listen";
    default:
      return "Read"; // article, poem, anything else
  }
}
''')
print("lib/actionLabel.ts: written")


def patch(path, pairs, marker):
    p = WEB / path
    src = rd(p)
    if marker in src:
        print(f"{path}: already done")
        return
    shutil.copy(p, str(p) + ".bak7")
    ok = True
    for old, new in pairs:
        if old not in src:
            print(f"  !! {path}: could not find: {old[:50]}...")
            ok = False
            continue
        src = src.replace(old, new, 1)
    wr(p, src)
    print(f"{path}: {'updated' if ok else 'partly updated, tell Claude'}")


# Hot picks card button
patch(
    "components/home/HotPicks.tsx",
    [
        ('import Link from "next/link";',
         'import Link from "next/link";\nimport { actionLabel } from "@/lib/actionLabel";'),
        ('Read <span aria-hidden="true">&rarr;</span>',
         '{actionLabel(first.content_type)} <span aria-hidden="true">&rarr;</span>'),
    ],
    "actionLabel",
)

# Our Series cards
patch(
    "components/SeriesSection.tsx",
    [
        ('import Link from "next/link";',
         'import Link from "next/link";\nimport { actionLabel } from "@/lib/actionLabel";'),
        ('{on ? "Read" : (<><span className="lbl-d">Read</span>',
         '{on ? actionLabel(piece.content_type) : (<><span className="lbl-d">{actionLabel(piece.content_type)}</span>'),
    ],
    "actionLabel",
)
print("DONE")
