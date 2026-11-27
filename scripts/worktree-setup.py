#!/usr/bin/env python3
"""Richt een ticket-worktree in naast de hoofdcheckout, zodat hij als Magento-root kan dienen.

Gebruik: python3 -I worktree-setup.py <hoofdcheckout> <worktree> <suffix>

<suffix> maakt namen per ticket uniek (bv. "795" of "outlet-334"); hij komt in het Redis-cacheprefix.

Wat er gebeurt — alleen met paden die in de worktree ontbreken én die git in de hoofdcheckout negeert
(niet-genegeerd werk van de gebruiker in de hoofdcheckout komt dus nooit mee):
- alles wordt **gekopieerd** (vendor, lib, setup, bin, dev, app/etc/env.php, buildbestanden, …): de worktree
  staat echt los van de hoofdcheckout, dus composer, builds en debugwerk in de worktree raken niets anders.
- pub/media wordt een symlink naar de hoofdcheckout (gedeelde afbeeldingen en uploads, vaak tientallen GB);
  pub/static begint leeg (per map gegenereerd).
- generated/ en var/ beginnen leeg (per map: gegenereerde code, cache, sessies).
- niet mee: .git, .idea, .claude, elke node_modules, en losse bestanden in de projectroot groter dan
  100 MB (archieven en dumps zoals media.tar.gz — Magento heeft ze niet nodig om te draaien).
- Redis-cache in env.php: eigen id_prefix (+wt<suffix>_), anders lezen worktree en hoofdcheckout
  elkaars cache. Bestandscache (var/cache) is al per map.
- pub/ticket-team-served.txt met het worktree-pad, voor de serveer-check; het pad komt in
  .git/info/exclude zodat git het nooit als nieuw bestand ziet.

Idempotent: wat er al staat, blijft staan. Faalt halverwege → opnieuw draaien vult aan.
"""
import os
import re
import subprocess
import sys

SKIP_TOP = {".git", ".idea", ".claude", "node_modules", "generated", "var"}
MARKER = "pub/ticket-team-served.txt"
BIG_FILE = 100 * 1024 * 1024


def git(cwd, *args, check=True):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, check=check)


def ignored(main, rel):
    return git(main, "check-ignore", "-q", "--no-index", rel, check=False).returncode == 0


def exists(path):
    return os.path.lexists(path)


def is_dir(path):
    return os.path.isdir(path) and not os.path.islink(path)


def copy(src, dst):
    subprocess.run(["cp", "-a", src, dst], check=True)


def fill(main, wt, rel, mode):
    """Vult <wt>/<rel> aan met wat in <main>/<rel> ontbreekt en genegeerd is, recursief in gedeelde mappen.

    mode "copy": kopiëren; mode "symlink": een symlink naar de hoofdcheckout (alleen voor pub/media).
    """
    for name in sorted(os.listdir(os.path.join(main, rel))):
        if name == "node_modules":
            continue
        child = os.path.join(rel, name) if rel else name
        src, dst = os.path.join(main, child), os.path.join(wt, child)
        if exists(dst):
            if is_dir(src) and is_dir(dst):
                fill(main, wt, child, mode)
            continue
        if not ignored(main, child):
            # Een map die zelf niet genegeerd is, kan genegeerde inhoud hebben (patroon "/vendor/*").
            # Wat niet genegeerd is en ontbreekt, is werk van de gebruiker in de hoofdcheckout: niet meenemen.
            if is_dir(src):
                os.makedirs(dst)
                fill(main, wt, child, mode)
                if not os.listdir(dst):
                    os.rmdir(dst)
            continue
        if mode == "symlink":
            os.symlink(src, dst)
        else:
            copy(src, dst)


def redis_prefix(env_file, suffix):
    php = r'''
      $file = $argv[1]; $suffix = $argv[2];
      $env = include $file; $changed = false;
      foreach (["default", "page_cache"] as $fe) {
        $cfg = $env["cache"]["frontend"][$fe] ?? null;
        if ($cfg && stripos($cfg["backend"] ?? "", "redis") !== false && !str_ends_with($cfg["id_prefix"] ?? "", $suffix)) {
          $env["cache"]["frontend"][$fe]["id_prefix"] = ($cfg["id_prefix"] ?? "") . $suffix;
          $changed = true;
        }
      }
      if ($changed) { file_put_contents($file, "<?php\nreturn " . var_export($env, true) . ";\n"); echo "Redis-cache: eigen id_prefix (+$suffix)\n"; }
    '''
    subprocess.run(["php", "-r", php, env_file, f"wt{suffix}_"], check=True)


def main():
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    main_dir, wt, suffix = (os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3])
    if not re.fullmatch(r"[A-Za-z0-9._-]+", suffix):
        sys.exit(f"FOUT: ongeldige suffix {suffix!r}")
    if not os.path.isfile(os.path.join(main_dir, "app/etc/env.php")):
        sys.exit(f"FOUT: {main_dir}/app/etc/env.php ontbreekt")
    if git(wt, "rev-parse", "--show-toplevel").stdout.strip() != wt:
        sys.exit(f"FOUT: {wt} is geen git-worktree")

    skipped = []
    for name in sorted(os.listdir(main_dir)):
        src, dst = os.path.join(main_dir, name), os.path.join(wt, name)
        if name in SKIP_TOP:
            continue
        if name == "pub":
            os.makedirs(dst, exist_ok=True)
            for child in sorted(os.listdir(src)):
                rel = f"pub/{child}"
                if child == "static" or rel == MARKER:
                    continue
                if child == "media":
                    if not exists(os.path.join(wt, rel)):
                        os.symlink(os.path.join(src, child), os.path.join(wt, rel))
                    elif not os.path.islink(os.path.join(wt, rel)):
                        fill(main_dir, wt, rel, "symlink")  # media/ is deels getrackt (.htaccess)
                    continue
                if exists(os.path.join(wt, rel)):
                    if is_dir(os.path.join(wt, rel)):
                        fill(main_dir, wt, rel, "copy")
                elif ignored(main_dir, rel):
                    copy(os.path.join(src, child), os.path.join(wt, rel))
            os.makedirs(os.path.join(wt, "pub/static"), exist_ok=True)
        elif exists(dst):
            if is_dir(dst):
                fill(main_dir, wt, name, "copy")  # bv. app/, of vendor/ met een getrackte .htaccess
        elif os.path.isfile(src) and os.path.getsize(src) > BIG_FILE:
            skipped.append(name)
        elif ignored(main_dir, name):
            copy(src, dst)
        elif is_dir(src):
            os.makedirs(dst)
            fill(main_dir, wt, name, "copy")
            if not os.listdir(dst):
                os.rmdir(dst)

    for name in ("generated", "var"):
        os.makedirs(os.path.join(wt, name), exist_ok=True)
        htaccess = os.path.join(main_dir, name, ".htaccess")
        if os.path.isfile(htaccess) and not exists(os.path.join(wt, name, ".htaccess")):
            copy(htaccess, os.path.join(wt, name, ".htaccess"))

    redis_prefix(os.path.join(wt, "app/etc/env.php"), suffix)

    common = git(wt, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    exclude = os.path.join(common, "info", "exclude")
    os.makedirs(os.path.dirname(exclude), exist_ok=True)
    lines = open(exclude).read().splitlines() if os.path.exists(exclude) else []
    if f"/{MARKER}" not in lines:
        with open(exclude, "a") as f:
            f.write(f"\n# ticket-team: serveer-marker in worktrees\n/{MARKER}\n")
    # De pub/media-symlink van een worktree is een bestand, geen map: een .gitignore-regel als "/pub/media/" of
    # "/pub/media/*" vangt hem niet, waardoor hij als nieuw bestand verschijnt (en met `git add -A` mee zou gaan).
    if "/pub/media" not in lines:
        with open(exclude, "a") as f:
            f.write("\n# ticket-team: pub/media is in worktrees een symlink naar de hoofdcheckout\n/pub/media\n")
    with open(os.path.join(wt, MARKER), "w") as f:
        f.write(wt + "\n")

    missing = [p for p in ("pub/index.php", "app/etc/env.php", "vendor/autoload.php") if not exists(os.path.join(wt, p))]
    if missing:
        sys.exit(f"FOUT: na het inrichten ontbreekt nog: {', '.join(missing)}")
    if skipped:
        print(f"Niet meegenomen (groter dan 100 MB, niet nodig om te draaien): {', '.join(skipped)}")
    print(f"OK: {wt} ingericht vanuit {main_dir} (kopieën; pub/media gedeeld via symlink)")


if __name__ == "__main__":
    main()
