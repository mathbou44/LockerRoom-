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
rm -rf /tmp/asc && mkdir -p /tmp/asc/meta /tmp/asc/images
# 3 dec 2026 (Codemagic : « 409 ... missing description, keywords, supportUrl ») : une NOUVELLE version arrive vide chez Apple ;
# on y recopie la description, les mots-cles, l'URL d'assistance (et marketing, texte promo) de la version EN LIGNE, langue par
# langue, sinon la soumission est refusee. Les textes restent ceux que Mathieu a ecrits dans App Store Connect.
LANGUES=$(ruby -e '
require "spaceship"
require "fileutils"
Spaceship::ConnectAPI.token = Spaceship::ConnectAPI::Token.from_json_file("/tmp/asc_cle.json")
app = Spaceship::ConnectAPI::App.get(app_id: "6827726629")
begin
  live = app.get_live_app_store_version(platform: Spaceship::ConnectAPI::Platform::IOS)
  (live ? live.get_app_store_version_localizations : []).each do |l|
    d = "/tmp/asc/meta/#{l.locale}"
    FileUtils.mkdir_p(d)
    { "description" => l.description, "keywords" => l.keywords, "support_url" => l.support_url,
      "marketing_url" => l.marketing_url, "promotional_text" => l.promotional_text }.each do |k, v|
      File.write("#{d}/#{k}.txt", v) if v && !v.to_s.strip.empty?
    end
  end
rescue StandardError => e
  STDERR.puts "version en ligne illisible : #{e.message}"
end
info = app.fetch_edit_app_info || app.fetch_live_app_info
puts info.get_app_info_localizations.map(&:locale).join(" ")' 2>/dev/null)
echo "Langues chez Apple : ${LANGUES:-?}"
[ -z "$LANGUES" ] && { echo "Fiche App Store : langues illisibles, rien envoye"; exit 0; }
for L in $LANGUES; do
  case "$L" in fr*) S=fr ;; en*) S=en ;; *) continue ;; esac
  # une langue absente de la version en ligne (ex. French a cote de French (Canada)) n'est pas touchee :
  # sinon deliver la cree vide et Apple refuse la soumission (description, mots-cles, URL d'assistance requis)
  [ -s "/tmp/asc/meta/$L/description.txt" ] || { echo "Fiche App Store : $L absente de la version en ligne, ignoree"; continue; }
  mkdir -p "/tmp/asc/meta/$L" "/tmp/asc/images/$L"
  cp "$S/subtitle.txt" "/tmp/asc/meta/$L/subtitle.txt"
  cp "$S/release_notes.txt" "/tmp/asc/meta/$L/release_notes.txt"     # « Nouveautes » : exige pour une mise a jour
  cp "$S"/0*.png "/tmp/asc/images/$L/"      # 0N.png = 6,9 po ; 0N_moyen.png = 6,3 po (remplace les vieilles du format moyen)
  for F in description keywords support_url; do
    [ -s "/tmp/asc/meta/$L/$F.txt" ] || echo "Fiche App Store : $L : $F absent de la version en ligne (Apple refusera la soumission)"
  done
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
