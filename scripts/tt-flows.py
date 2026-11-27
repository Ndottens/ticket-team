#!/usr/bin/env python3
"""Vangnet voor de rooktest: welke happy flows raakt de diff, en staan die in het plan?

De planner kiest in plan.md (sectie "Geraakte flows") welke happy flows het ticket raakt; de gebruiker keurt dat
goed bij checkpoint 1. Na de bouw legt dit script de echte diff naast een kaart van Magento-paden naar flows en
waarschuwt als de diff een flow raakt die niet in het plan staat (de bouw ging breder dan gepland).
De kaart is grof en bewust ruim: een waarschuwing is een vraag aan de orchestrator, geen besluit.

Gebruik: python3 -I tt-flows.py <dossier>

Uitvoer: PLAN (flows uit plan.md), DIFF (flows die de diff raakt, met een voorbeeldbestand), en per flow die in de
diff zit maar niet in het plan een regel WAARSCHUWING. Flows die niet in testkit.json staan, worden genoemd.
"""
import json
import os
import re
import subprocess
import sys

FLOWS = ("catalogus", "zoeken", "pdp", "winkelwagen", "bestellen", "account", "admin")

# (patroon op het pad, flows). Volgorde maakt niet uit: elk patroon dat past, telt.
MAP = [
    (r"(^|/)(Magento_)?Checkout/|checkout|onepage|Hyva_?Checkout|/Quote/|Magento_Quote|/Sales/|Magento_Sales|"
     r"[Pp]ayment|[Ss]hipping|OfflinePayments|Magento_Tax|SalesRule|/Order/", ("winkelwagen", "bestellen")),
    (r"checkout_cart|minicart|[Cc]art", ("winkelwagen",)),
    (r"catalog_category|[Cc]ategory|[Ll]ayered|product/list|ProductList|Elasticsuite.*Catalog|Navigation",
     ("catalogus",)),
    (r"CatalogSearch|[Ss]earch|[Aa]lgolia|Elasticsuite|OpenSearch|Autocomplete", ("zoeken",)),
    (r"catalog_product_view|product/view|ConfigurableProduct|Swatches|ProductPage|Pdp|/Gallery|Review",
     ("pdp",)),
    (r"(^|/)(Magento_)?Catalog/|/Catalog/|Magento_Catalog|[Pp]rice|Inventory|Msrp", ("catalogus", "pdp")),
    (r"customer_account|(^|/)(Magento_)?Customer/|Magento_Customer|[Ll]ogin|[Rr]egist", ("account",)),
    (r"adminhtml|etc/acl\.xml|etc/adminhtml/|system\.xml|/Controller/Adminhtml/|/Block/Adminhtml/", ("admin",)),
]

# Een regel in "Geraakte flows" die een flow uitsluit ("admin: niet geraakt").
NOT_HIT = r"(?i)niet geraakt|niet van toepassing|n\.v\.t|^\s*[-*]?\s*geen\b"

# Paden die de hele frontend raken: alle flows behalve admin.
BROAD = (r"(^|/)default(_head_blocks)?\.xml$|/web/css/|tailwind|requirejs-config\.js$|/web/js/|"
         r"(^|/)app/etc/config\.php$|(^|/)composer\.lock$|/Magento_Theme/|/layout/default\.xml$|csp_whitelist\.xml$|"
         r"(^|/)app/design/frontend/[^/]+/[^/]+/(theme\.xml|registration\.php)$")


def git(folder, *args):
    out = subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True)
    return out.stdout if out.returncode == 0 else ""


def preference_on_core(folder, path):
    """Een di.xml met een preference op een core-klasse raakt alles."""
    if not path.endswith("di.xml"):
        return False
    full = os.path.join(folder, path)
    return os.path.exists(full) and re.search(r'<preference\s+for="\\?Magento\\', open(full).read()) is not None


def main():
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    dossier = os.path.abspath(sys.argv[1])
    state = json.load(open(os.path.join(dossier, "state.json")))
    folder = state.get("workspace_path") if state.get("workspace_mode") == "worktree" else state.get("repo_path")
    base, branch = state.get("base_branch"), state.get("branch")
    if not (folder and base and branch):
        print("FOUT: ticketmap, base_branch of branch ontbreekt in de state")
        sys.exit(1)
    files = [f for f in git(folder, "diff", "--name-only", f"origin/{base}...{branch}").splitlines() if f.strip()]
    if not files:
        files = [f for f in git(folder, "diff", "--name-only", f"{base}...{branch}").splitlines() if f.strip()]

    hit = {}
    for path in files:
        flows = set()
        if re.search(BROAD, path) or preference_on_core(folder, path):
            flows |= set(FLOWS) - {"admin"}
        for pattern, names in MAP:
            if re.search(pattern, path):
                flows |= set(names)
        for name in flows:
            hit.setdefault(name, path)

    plan_path = os.path.join(dossier, "plan.md")
    plan_text = open(plan_path).read() if os.path.exists(plan_path) else ""
    section = re.search(r"^##\s+Geraakte flows.*?\n(.*?)(?=^##\s|\Z)", plan_text, re.S | re.M)
    planned = set()
    for line in (section.group(1).splitlines() if section else []):
        if re.search(NOT_HIT, line):
            continue  # "admin: niet geraakt — alleen frontend" noemt de flow juist niet
        planned |= {n for n in FLOWS if re.search(rf"(?<![\w-]){n}(?![\w-])", line)}

    kit_path = os.path.join(os.path.dirname(dossier), "testkit.json")
    known = set()
    if os.path.exists(kit_path):
        try:
            known = set((json.load(open(kit_path)).get("flows") or {}).keys())
        except ValueError:
            pass

    print(f"PLAN: {', '.join(sorted(planned)) or 'geen'}" + ("" if section else " (sectie 'Geraakte flows' ontbreekt in plan.md)"))
    print(f"DIFF: {len(files)} bestand(en) · " + (", ".join(f"{n} ({hit[n]})" for n in sorted(hit)) or "geen flow herkend"))
    for name in sorted(set(hit) - planned):
        print(f"WAARSCHUWING: de diff raakt '{name}' ({hit[name]}), maar het plan noemt die flow niet — "
              f"neem hem mee in de suite of leg uit waarom niet")
    missing = (planned | set(hit)) - known
    if missing and known:
        print(f"NIET IN TESTKIT: {', '.join(sorted(missing))} — de tester legt deze flows vast in testkit.json")
    elif not known:
        print("NIET IN TESTKIT: testkit.json heeft nog geen flows")


if __name__ == "__main__":
    main()
