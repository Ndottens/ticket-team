#!/usr/bin/env bash
# Laat de lokale URL van een magebox-omgeving naar <map> wijzen (magebox start in die map).
#
# Gebruik: url-switch.sh <map>
#
# Draai dit alleen na een expliciet ja van de gebruiker als de URL nu van een ander ticket is;
# de lock (env-lock.py) regelt de orchestrator zelf. Weigert als app/etc/env.php ontbreekt:
# magebox start zou dan een nieuwe aanmaken met een willekeurige crypt key.
# Bijwerking van magebox start: Redis FLUSHALL (cache van álle projecten) en een nginx/php-fpm-reload.
# Sluit af met de serveer-check (env-info.py); exit 1 als de URL daarna niet naar <map> wijst.
set -euo pipefail

target="$(cd "${1:?map ontbreekt}" && pwd)"
here="$(cd "$(dirname "$0")" && pwd)"

[ -f "$target/app/etc/env.php" ] || { echo "FOUT: $target/app/etc/env.php ontbreekt — niet starten" >&2; exit 1; }
[ -f "$target/pub/index.php" ] || { echo "FOUT: $target is niet ingericht (pub/index.php ontbreekt)" >&2; exit 1; }

(cd "$target" && magebox start < /dev/null > /dev/null 2>&1) || { echo "FOUT: magebox start faalde in $target" >&2; exit 1; }

# Alleen in developer mode bouwt Magento generated/ en pub/static zelf op; in default/production mode heeft elke
# map een eigen di:compile en static-content:deploy nodig.
mode="$(cd "$target" && php bin/magento deploy:mode:show 2>/dev/null | grep -oE 'developer|production|default' | head -1 || true)"
if [ -n "$mode" ] && [ "$mode" != "developer" ]; then
  echo "WAARSCHUWING: $target draait in $mode mode — draai daar setup:di:compile en setup:static-content:deploy, anders mist de URL gegenereerde code en assets." >&2
fi

info="$(python3 -I "$here/env-info.py" "$target")"
echo "$info"
python3 -I -c 'import json,sys; sys.exit(0 if json.loads(sys.argv[1]).get("serves_folder") else 1)' "$info" \
  || { echo "FOUT: de URL wijst na magebox start niet naar $target" >&2; exit 1; }
