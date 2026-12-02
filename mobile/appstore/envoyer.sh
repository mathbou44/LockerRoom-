#!/bin/bash
# 2 dec 2026 (Mathieu : « pousse tout dans Apple ») : a chaque build Codemagic, la fiche App Store de la nouvelle version
# recoit les images (mobile/appstore/fr et en, 1290 x 2796 = iPhone 6,9 po) et le sous-titre (subtitle.txt), par fastlane
# deliver avec la cle API d'App Store Connect de l'integration Codemagic. Seulement les langues qui existent deja chez Apple
# (on n'en cree jamais une : il lui manquerait la description). Jamais bloquant : si ca echoue, le build continue.
set -u
cd "$(dirname "$0")"
VERSION="${1:-}"
if [ -z "${APP_STORE_CONNECT_KEY_IDENTIFIER:-}" ] || [ -z "${APP_STORE_CONNECT_ISSUER_ID:-}" ] || [ -z "${APP_STORE_CONNECT_PRIVATE_KEY:-}" ] || [ -z "$VERSION" ]; then
  echo "Fiche App Store : cle API ou version absente, rien envoye"; exit 0; fi
python3 - <<'PY'
import json, os
json.dump({"key_id": os.environ["APP_STORE_CONNECT_KEY_IDENTIFIER"], "issuer_id": os.environ["APP_STORE_CONNECT_ISSUER_ID"],
           "key": os.environ["APP_STORE_CONNECT_PRIVATE_KEY"], "in_house": False}, open("/tmp/asc_cle.json", "w"))
PY
LANGUES=$(ruby -e '
require "spaceship"
Spaceship::ConnectAPI.token = Spaceship::ConnectAPI::Token.from_json_file("/tmp/asc_cle.json")
app = Spaceship::ConnectAPI::App.get(app_id: "6827726629")
info = app.fetch_edit_app_info || app.fetch_live_app_info
puts info.get_app_info_localizations.map(&:locale).join(" ")' 2>/dev/null)
echo "Langues chez Apple : ${LANGUES:-?}"
[ -z "$LANGUES" ] && { echo "Fiche App Store : langues illisibles, rien envoye"; exit 0; }
rm -rf /tmp/asc && mkdir -p /tmp/asc/meta /tmp/asc/images
for L in $LANGUES; do
  case "$L" in fr*) S=fr ;; en*) S=en ;; *) continue ;; esac
  mkdir -p "/tmp/asc/meta/$L" "/tmp/asc/images/$L"
  cp "$S/subtitle.txt" "/tmp/asc/meta/$L/subtitle.txt"
  cp "$S"/0*.png "/tmp/asc/images/$L/"
done
fastlane deliver --api_key_path /tmp/asc_cle.json --app_identifier com.slabcoach.app --platform ios \
  --app_version "$VERSION" --skip_binary_upload true --skip_app_version_update false \
  --metadata_path /tmp/asc/meta --screenshots_path /tmp/asc/images --overwrite_screenshots true \
  --submit_for_review false --automatic_release false --force true --run_precheck_before_submit false \
  --ignore_language_directory_validation true \
  && echo "Fiche App Store : images et sous-titre envoyes (version $VERSION)" \
  || echo "Fiche App Store : l'envoi a echoue (le build continue)"
rm -f /tmp/asc_cle.json
exit 0
