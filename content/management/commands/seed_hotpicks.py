from django.core.management.base import BaseCommand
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
