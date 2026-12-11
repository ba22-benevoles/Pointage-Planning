#!/usr/bin/env python3
"""
Rend paramétrable la durée forfaitaire d'une session non clôturée dans index.html
(régularisation au kiosque, message d'avertissement, réglage dans l'onglet Paramètres).

Usage :  python3 -I patch_forfait.py ~/Kiosque_pointage/Dossier_netlify/index.html
Une copie index.html.avant_forfait est faite. Rien n'est modifié si un repère manque.
Prérequis : migration_forfait_parametrable.sql exécutée sur la base.
"""
import shutil
import sys

REMPLACEMENTS = [
    # 1. Variable globale
    ("  let POSTES_CONFIG = [];  // [ { id, nom, min, max } ]\n",
     "  let POSTES_CONFIG = [];  // [ { id, nom, min, max } ]\n"
     "  let FORFAIT_MINUTES = 180; // durée forfaitaire d'une session non clôturée (table parametres)\n"),

    # 2. Affichage d'une durée en « 3h » / « 3h30 »
    ("  function formatDate(iso) { const [y,m,d] = iso.split('-'); return `${d}/${m}/${y}`; }\n",
     "  function formatDate(iso) { const [y,m,d] = iso.split('-'); return `${d}/${m}/${y}`; }\n"
     "  function formatDuree(min) { const h = Math.floor(min / 60), m = min % 60; return h + 'h' + (m ? String(m).padStart(2, '0') : ''); }\n"),

    # 3. Chargement du paramètre avec le reste des données
    ("  async function chargerTout() {\n    await chargerPostes();\n",
     "  async function chargerForfait() {\n"
     "    const { data, error } = await sb.from('parametres').select('valeur').eq('cle', 'forfait_session_minutes').maybeSingle();\n"
     "    if (error) { console.error(error); return; }\n"
     "    if (data) FORFAIT_MINUTES = parseInt(data.valeur, 10) || 180;\n"
     "  }\n\n"
     "  async function chargerTout() {\n    await chargerForfait();\n    await chargerPostes();\n"),

    # 4. Message de régularisation au kiosque
    ("cette ancienne session sera close avec une durée forfaitaire de 3h, puis",
     "cette ancienne session sera close avec une durée forfaitaire de ${formatDuree(FORFAIT_MINUTES)}, puis"),

    # 5. Calcul du départ forfaitaire
    ("      // 1. Clôture l'ancienne session ouverte avec une durée forfaitaire de 3h\n",
     "      // 1. Clôture l'ancienne session ouverte avec la durée forfaitaire du site (FORFAIT_MINUTES)\n"),
    ("        depart.setHours(depart.getHours() + 3);\n",
     "        depart.setMinutes(depart.getMinutes() + FORFAIT_MINUTES);\n"),

    # 6. Réglage dans l'onglet Paramètres
    ("        <button class=\"btn-save\" id=\"btnSaveParametres\">Enregistrer cette année</button>\n      </div>\n",
     "        <button class=\"btn-save\" id=\"btnSaveParametres\">Enregistrer cette année</button>\n      </div>\n\n"
     "      <div class=\"conge-form\">\n"
     "        <div style=\"font-weight:700; color:var(--ink); margin-bottom:6px;\">Session non clôturée</div>\n"
     "        <p style=\"color:var(--ink-soft); font-size:13px; margin:0 0 12px;\">Durée comptée quand un bénévole a pointé son arrivée mais pas son départ (régularisation au kiosque et bilans).</p>\n"
     "        <div class=\"field-row\" style=\"align-items:flex-end;\">\n"
     "          <div class=\"field\" style=\"flex:0 0 220px;\"><label>Durée forfaitaire (minutes)</label><input type=\"number\" id=\"paramForfait\" min=\"30\" max=\"720\" step=\"15\"></div>\n"
     "          <div class=\"field\" style=\"flex:0 0 auto;\"><button class=\"btn-save\" id=\"btnSaveForfait\">Enregistrer</button></div>\n"
     "        </div>\n"
     "      </div>\n"),
    ("  async function chargerParametres() {\n",
     "  async function chargerParametres() {\n"
     "    await chargerForfait();\n"
     "    document.getElementById('paramForfait').value = FORFAIT_MINUTES;\n"),
    ("  // ====================================================\n  // MODE ADMIN — BILANS ANNUELS\n",
     "  // ---- Durée forfaitaire d'une session non clôturée\n"
     "  document.getElementById('btnSaveForfait').onclick = async () => {\n"
     "    const val = parseInt(document.getElementById('paramForfait').value, 10);\n"
     "    if (!val || val < 30 || val > 720) { alert('Durée invalide (entre 30 et 720 minutes).'); return; }\n"
     "    const { error } = await sb.from('parametres').upsert({ cle: 'forfait_session_minutes', valeur: String(val) });\n"
     "    if (error) { alert('Erreur : ' + error.message); return; }\n"
     "    FORFAIT_MINUTES = val;\n"
     "    showToast(`Durée forfaitaire : ${formatDuree(val)}.`);\n"
     "  };\n\n"
     "  // ====================================================\n  // MODE ADMIN — BILANS ANNUELS\n"),
]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    chemin = sys.argv[1]
    page = open(chemin, encoding="utf-8").read()
    if "FORFAIT_MINUTES" in page:
        sys.exit("Déjà appliqué : rien à faire.")
    manquants = [ancien[:70] for ancien, _ in REMPLACEMENTS if page.count(ancien) != 1]
    if manquants:
        sys.exit("Repère(s) introuvable(s) ou en double, rien n'est modifié :\n  - " + "\n  - ".join(manquants))
    for ancien, nouveau in REMPLACEMENTS:
        page = page.replace(ancien, nouveau, 1)
    shutil.copy(chemin, chemin + ".avant_forfait")
    open(chemin, "w", encoding="utf-8").write(page)
    print(f"{len(REMPLACEMENTS)} modifications appliquées à {chemin} (copie : {chemin}.avant_forfait)")


if __name__ == "__main__":
    main()
