#!/usr/bin/env python3
"""Serveer-check: welke map serveert de lokale URL van deze magebox-omgeving nu?

Gebruik: python3 -I env-info.py <map> [--quick]

<map> is een checkout of worktree van het project. Uitvoer (JSON):
  folder          de git-root van <map>
  main            de hoofdcheckout (bij een worktree de map waar .git woont)
  env_name        magebox-naam uit .magebox.yaml van <map>
  hosts           alle domeinen uit .magebox.yaml
  test_url        https://<eerste domein>
  served_root     de map waar de vhost nu naar wijst ($MAGE_ROOT zonder /pub), of null (geen vhost:
                  magebox gestopt — de URL is dan van niemand)
  served_branch   de branch die in served_root uitgecheckt staat, of null
  marker          inhoud van https://<host>/ticket-team-served.txt (null bij 404; weggelaten met --quick)
  consistent      vhost en marker spreken elkaar niet tegen; false alleen als de marker een ánder pad
                  noemt dan de vhost (weggelaten met --quick)
  serves_folder   served_root is <map> en de check is consistent

--quick slaat de curl over (voor de statusregel, die elke paar seconden draait).
"""
import json
import os
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request


def git(folder, *args):
    out = subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else None


def read_magebox_yaml(folder):
    """Leest name en domains[].host uit .magebox.yaml (en .magebox.local.yaml), zonder yaml-module."""
    name, hosts = None, []
    for fname in (".magebox.yaml", ".magebox.local.yaml"):
        path = os.path.join(folder, fname)
        if not os.path.exists(path):
            continue
        text = re.sub(r"\s+#.*$", "", open(path).read(), flags=re.M)  # commentaar achter waarden weg
        m = re.search(r"^name:\s*['\"]?([^'\"\n]+?)['\"]?\s*$", text, re.M)
        if m:
            name = m.group(1)
        block = re.search(r"^domains:\s*\n((?:[ \t]+.*\n?|\s*\n)*)", text, re.M)
        if block:
            found = re.findall(r"^\s*-?\s*host:\s*['\"]?([^'\"\s]+)", block.group(1), re.M)
            if found:
                hosts = found
    return name, hosts


def served_root(env_name, hosts):
    vhosts = os.path.expanduser("~/.magebox/nginx/vhosts")
    for host in hosts:
        path = os.path.join(vhosts, f"{env_name}-{host}.conf")
        if os.path.exists(path):
            m = re.search(r"set \$MAGE_ROOT\s+(\S+?)/?;", open(path).read())
            if m:
                root = m.group(1)
                return root[:-4] if root.endswith("/pub") else root
    return None


def fetch_marker(host):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(f"https://{host}/ticket-team-served.txt", context=ctx, timeout=10) as r:
            body = r.read(4096).decode(errors="replace").strip()
    except (urllib.error.URLError, OSError):
        return None
    # Alleen een echte marker telt: één regel met een absoluut pad. Een 404 die naar de homepage
    # doorverwijst (200 met HTML) is geen marker.
    return body if re.fullmatch(r"/[^\s<>]*", body) else None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    quick = "--quick" in sys.argv
    if not args:
        print("gebruik: env-info.py <map> [--quick]", file=sys.stderr)
        sys.exit(2)

    folder = git(os.path.abspath(args[0]), "rev-parse", "--show-toplevel")
    if not folder:
        print(json.dumps({"error": f"{args[0]} is geen git-checkout"}))
        sys.exit(1)
    common = git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir")
    main_checkout = os.path.dirname(common) if common else folder

    env_name, hosts = read_magebox_yaml(folder)
    info = {
        "folder": folder,
        "main": main_checkout,
        "env_name": env_name,
        "hosts": hosts,
        "test_url": f"https://{hosts[0]}" if hosts else None,
        "served_root": None,
        "served_branch": None,
    }
    if not env_name or not hosts:
        info["error"] = "geen magebox-project (.magebox.yaml zonder name of domains)"
        print(json.dumps(info, indent=2))
        sys.exit(1)

    root = served_root(env_name, hosts)
    info["served_root"] = root
    if root and os.path.isdir(root):
        info["served_branch"] = git(root, "branch", "--show-current")

    if quick:
        info["serves_folder"] = root == folder
    else:
        marker = fetch_marker(hosts[0])
        info["marker"] = marker
        # Een ingerichte worktree heeft een marker met zijn eigen pad; de hoofdcheckout heeft er geen.
        # Geen marker bij een worktree (bv. met de hand weggehaald) bewijst niets: dan geldt de vhost.
        # Alleen een marker met een ánder pad dan de vhost is een tegenspraak.
        info["consistent"] = marker is None or marker == root
        info["serves_folder"] = root == folder and info["consistent"]

    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
