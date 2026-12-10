#!/usr/bin/env bash
# Génère la version d'un site (Saint-Brieuc, etc.) du pointage à partir du code de Lannion.
#
# Usage :   ./build_site.sh sites/sb.env
# Résultat : Dossier_<site>/  +  <site>.zip  (à déposer sur statichost)
# À relancer après chaque modification de Dossier_netlify.
#
# Prérequis : qrencode, zip, python3   (sudo apt install qrencode zip)
set -euo pipefail

if [[ $# -ne 1 || ! -f "$1" ]]; then
  echo "Usage : $0 sites/<site>.env" >&2
  exit 1
fi

# --- Réglages du site (fichier .env) ---
# shellcheck source=/dev/null
source "$1"
: "${SITE_CODE:?SITE_CODE manquant}" "${SITE_NOM:?SITE_NOM manquant}"
: "${SUPABASE_URL_SITE:?SUPABASE_URL_SITE manquant}" "${SUPABASE_KEY_SITE:?SUPABASE_KEY_SITE manquant}"
: "${DOMAINE:?DOMAINE manquant}"

BASE="$HOME/Kiosque_pointage"
SRC="$BASE/Dossier_netlify"
DST="$BASE/Dossier_$SITE_CODE"
ZIP="$BASE/$SITE_CODE.zip"

# --- Valeurs de Lannion présentes dans le code source ---
LANNION_URL='https://pljyvybrcjrhmguewrzy.supabase.co'
LANNION_KEY='sb_publishable_lkpGFUjhjG2nHBGbi7uB1w_9FanU5Q_'
LANNION_DOMAINE='pointage.esl22.fr'

command -v qrencode >/dev/null || { echo "qrencode absent : sudo apt install qrencode" >&2; exit 1; }

rm -rf "$DST"
cp -r "$SRC" "$DST"

# 1. Connexion Supabase, adresse du site et nom du site
find "$DST" -type f \( -name '*.html' -o -name '*.js' \) -print0 | xargs -0 sed -i \
  -e "s|$LANNION_URL|$SUPABASE_URL_SITE|g" \
  -e "s|$LANNION_KEY|$SUPABASE_KEY_SITE|g" \
  -e "s|$LANNION_DOMAINE|$DOMAINE|g" \
  -e "s|Lannion|$SITE_NOM|g"

# 2. QR code « Signaler une absence » : régénéré pour l'adresse du site
URL_ABSENCE="https://$DOMAINE/absence.html"
qrencode -t SVG -m 1 -o "$DST/.qr.svg" "$URL_ABSENCE"
python3 - "$DST/index.html" "$DST/.qr.svg" <<'PY'
import re, sys
page_path, qr_path = sys.argv[1], sys.argv[2]
page = open(page_path, encoding="utf-8").read()
qr = open(qr_path, encoding="utf-8").read()
qr = qr[qr.index("<svg"):]                                   # retire l'en-tête XML
qr = re.sub(r'<svg[^>]*?(viewBox="[^"]*")[^>]*>',
            r'<svg width="220" height="220" role="img" aria-label="QR code vers la page Signaler une absence" \1 xmlns="http://www.w3.org/2000/svg">',
            qr, count=1)
qr = " ".join(qr.split())                                    # sur une seule ligne
ancien = re.compile(r'<svg width="220" height="220" role="img" aria-label="QR code vers la page Signaler une absence".*?</svg>', re.S)
page, n = ancien.subn(lambda m: qr, page, count=1)
if n != 1:
    sys.exit("QR code introuvable dans index.html : rien remplacé")
open(page_path, "w", encoding="utf-8").write(page)
PY
rm -f "$DST/.qr.svg"

# 3. Vérifications
echo "--- Restes de Lannion (doit afficher « aucun ») :"
grep -rn "pljyvybrcjrhmguewrzy\|$LANNION_KEY\|Lannion\|$LANNION_DOMAINE" "$DST" || echo "aucun"
echo "--- QR code : $URL_ABSENCE"

rm -f "$ZIP"
(cd "$DST" && zip -qr "$ZIP" .)
echo "--- Zip prêt à déposer sur statichost : $ZIP"
