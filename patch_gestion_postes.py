#!/usr/bin/env python3
"""
Gestion des postes dans l'onglet Paramètres de l'admin :
  - case « Au planning » par poste : un poste décoché n'est plus proposé dans les
    nouveaux plannings ni dans les fiches ; les semaines déjà enregistrées le gardent
    tant que quelqu'un y est affecté (effet à partir de la prochaine semaine planifiée) ;
  - renommer un poste, modifier son min ;
  - ajouter un poste ; supprimer un poste qui n'a jamais servi.

Usage :  python3 -I patch_gestion_postes.py ~/Kiosque_pointage/Dossier_netlify/index.html
Prérequis : migration_gestion_postes.sql exécutée sur la base.
Une copie index.html.avant_postes est faite. Rien n'est modifié si un repère manque.
"""
import shutil
import sys

R = []  # (ancien, nouveau)

# 1. Texte et en-tête du tableau des postes + formulaire d'ajout
R.append((
    '''      <div style="font-weight:700; color:var(--ink); margin: 32px 0 14px;">Seuils d'alerte par poste</div>
      <p style="color:var(--ink-soft); font-size:13px; margin-bottom:14px;">
        Si un poste tombe à ce seuil (ou moins) suite à un désistement après validation du planning,
        un email d'alerte est envoyé automatiquement à tous les bénévoles qualifiés sur ce poste.
        Laisser vide pour désactiver l'alerte sur ce poste.
      </p>
      <table>
        <thead><tr><th>Poste</th><th>Min</th><th>Max</th><th>Seuil d'alerte</th></tr></thead>
        <tbody id="tbodySeuils"></tbody>
      </table>
''',
    '''      <div style="font-weight:700; color:var(--ink); margin: 32px 0 14px;">Postes</div>
      <p style="color:var(--ink-soft); font-size:13px; margin-bottom:8px;">
        <strong>Au planning</strong> : décocher un poste le retire des nouveaux plannings et des fiches
        (les qualifications sont conservées). Les semaines déjà enregistrées ne changent pas :
        l'effet commence à la prochaine semaine planifiée.
      </p>
      <p style="color:var(--ink-soft); font-size:13px; margin-bottom:14px;">
        <strong>Seuil d'alerte</strong> : si un poste tombe à ce seuil (ou moins) suite à un désistement après validation du planning,
        un email d'alerte est envoyé automatiquement à tous les bénévoles qualifiés sur ce poste.
        Laisser vide pour désactiver l'alerte sur ce poste.
      </p>
      <table>
        <thead><tr><th title="Proposé dans les nouveaux plannings et dans les fiches">Au planning</th><th>Poste</th><th>Min</th><th>Max</th><th>Seuil d'alerte</th><th></th></tr></thead>
        <tbody id="tbodySeuils"></tbody>
      </table>
      <div class="conge-form" style="margin-top:14px;">
        <div style="font-weight:700; color:var(--ink); margin-bottom:10px;">Ajouter un poste</div>
        <div class="field-row" style="align-items:flex-end;">
          <div class="field"><label>Nom</label><input type="text" id="nouveauPosteNom" placeholder="Ex. Accueil"></div>
          <div class="field" style="flex:0 0 100px;"><label>Min</label><input type="number" id="nouveauPosteMin" min="0" value="0"></div>
          <div class="field" style="flex:0 0 100px;"><label>Max</label><input type="number" id="nouveauPosteMax" min="0" placeholder="illimité"></div>
          <div class="field" style="flex:0 0 auto;"><button class="btn-save" id="btnAjouterPoste">Ajouter</button></div>
        </div>
      </div>
'''))

# 2. Chargement : on garde l'information « au planning »
R.append((
    "    POSTES_CONFIG = data.map(p => ({ id: p.id, nom: p.nom, min: p.effectif_min, max: p.effectif_max, seuil_alerte: p.seuil_alerte }));\n"
    "\n"
    "    const filtre = document.getElementById('planningFiltrePoste');\n"
    "    filtre.innerHTML = '<option value=\"\">Tous les postes</option>' +\n"
    "      POSTES_CONFIG.map(p => `<option value=\"${p.nom}\">${p.nom}</option>`).join('');\n",
    "    POSTES_CONFIG = data.map(p => ({ id: p.id, nom: p.nom, min: p.effectif_min, max: p.effectif_max, seuil_alerte: p.seuil_alerte, dans_planning: p.dans_planning !== false }));\n"
    "\n"
    "    const filtre = document.getElementById('planningFiltrePoste');\n"
    "    filtre.innerHTML = '<option value=\"\">Tous les postes</option>' +\n"
    "      POSTES_CONFIG.map(p => `<option value=\"${p.nom}\">${p.nom}${p.dans_planning ? '' : ' (hors planning)'}</option>`).join('');\n"
))

# 3. Tableau des postes : nouvelles colonnes (au planning, nom, min, suppression)
R.append((
    "    POSTES_CONFIG.forEach(p => {\n"
    "      const tr = document.createElement('tr');\n"
    "      tr.innerHTML = `\n"
    "        <td>${p.nom}</td>\n"
    "        <td>${p.min}</td>\n"
    "        <td></td>\n"
    "        <td></td>\n"
    "      `;\n"
    "      const tds = tr.querySelectorAll('td');\n"
    "      const tdMax = tds[2];\n"
    "      const tdSeuil = tds[3];\n",
    "    POSTES_CONFIG.forEach(p => {\n"
    "      const tr = document.createElement('tr');\n"
    "      if (!p.dans_planning) tr.style.color = 'var(--ink-soft)';\n"
    "      tr.innerHTML = `<td style=\"text-align:center;\"></td><td></td><td></td><td></td><td></td><td></td>`;\n"
    "      const tds = tr.querySelectorAll('td');\n"
    "      const tdPlanning = tds[0], tdNom = tds[1], tdMin = tds[2], tdMax = tds[3], tdSeuil = tds[4], tdSuppr = tds[5];\n"
    "\n"
    "      // Case « Au planning »\n"
    "      const cbPlanning = document.createElement('input');\n"
    "      cbPlanning.type = 'checkbox';\n"
    "      cbPlanning.checked = p.dans_planning;\n"
    "      cbPlanning.title = 'Proposé dans les nouveaux plannings et dans les fiches';\n"
    "      cbPlanning.onchange = async () => {\n"
    "        const { error } = await sb.from('postes').update({ dans_planning: cbPlanning.checked }).eq('id', p.id);\n"
    "        if (error) { alert('Erreur : ' + error.message); cbPlanning.checked = p.dans_planning; return; }\n"
    "        showToast(cbPlanning.checked\n"
    "          ? `« ${p.nom} » est de nouveau proposé dans les plannings.`\n"
    "          : `« ${p.nom} » ne sera plus proposé dans les nouveaux plannings (les semaines enregistrées ne changent pas).`);\n"
    "        await chargerPostes();\n"
    "      };\n"
    "      tdPlanning.appendChild(cbPlanning);\n"
    "\n"
    "      // Nom du poste, modifiable\n"
    "      const inputNom = document.createElement('input');\n"
    "      inputNom.type = 'text';\n"
    "      inputNom.value = p.nom;\n"
    "      inputNom.style.width = '100%';\n"
    "      inputNom.onchange = async () => {\n"
    "        const nom = inputNom.value.trim();\n"
    "        if (!nom || POSTES_CONFIG.some(x => x.id !== p.id && x.nom.toLowerCase() === nom.toLowerCase())) {\n"
    "          alert('Nom vide ou déjà utilisé par un autre poste.'); inputNom.value = p.nom; return;\n"
    "        }\n"
    "        if (p.nom === 'Chauffeur' && !confirm('Le poste « Chauffeur » porte la ligne Lavage des camions et les cases 🚚 / Accompagnant : elles disparaîtront s\\'il est renommé. Renommer quand même ?')) {\n"
    "          inputNom.value = p.nom; return;\n"
    "        }\n"
    "        const { error } = await sb.from('postes').update({ nom }).eq('id', p.id);\n"
    "        if (error) { alert('Erreur : ' + error.message); inputNom.value = p.nom; return; }\n"
    "        showToast(`Poste renommé : ${nom}.`);\n"
    "        await chargerPostes();\n"
    "        await chargerBenevoles();\n"
    "      };\n"
    "      tdNom.appendChild(inputNom);\n"
    "\n"
    "      // Min, modifiable\n"
    "      const inputMin = document.createElement('input');\n"
    "      inputMin.type = 'number';\n"
    "      inputMin.min = '0';\n"
    "      inputMin.style.width = '70px';\n"
    "      inputMin.value = p.min ?? 0;\n"
    "      inputMin.onchange = async () => {\n"
    "        const val = parseInt(inputMin.value, 10);\n"
    "        if (isNaN(val) || val < 0 || (p.max !== null && val > p.max)) {\n"
    "          alert('Min invalide (au moins 0, et pas plus que le max).'); inputMin.value = p.min ?? 0; return;\n"
    "        }\n"
    "        const { error } = await sb.from('postes').update({ effectif_min: val }).eq('id', p.id);\n"
    "        if (error) { alert('Erreur : ' + error.message); return; }\n"
    "        p.min = val;\n"
    "        showToast(`Effectif min mis à jour pour ${p.nom}.`);\n"
    "      };\n"
    "      tdMin.appendChild(inputMin);\n"
    "\n"
    "      // Suppression (refusée par la base si le poste a déjà servi)\n"
    "      const btnSuppr = document.createElement('button');\n"
    "      btnSuppr.className = 'btn-remove';\n"
    "      btnSuppr.textContent = 'Supprimer';\n"
    "      btnSuppr.onclick = async () => {\n"
    "        if (!confirm(`Supprimer définitivement le poste « ${p.nom} » ?`)) return;\n"
    "        const { error } = await sb.rpc('supprimer_poste', { p_id: p.id });\n"
    "        if (error) { alert(error.message); return; }\n"
    "        showToast(`Poste « ${p.nom} » supprimé.`);\n"
    "        await chargerPostes();\n"
    "      };\n"
    "      tdSuppr.appendChild(btnSuppr);\n"
))

# 4. Ajout d'un poste
R.append((
    "  async function chargerBenevoles() {\n",
    "  document.getElementById('btnAjouterPoste').onclick = async () => {\n"
    "    const nom = document.getElementById('nouveauPosteNom').value.trim();\n"
    "    const min = parseInt(document.getElementById('nouveauPosteMin').value || '0', 10);\n"
    "    const maxTxt = document.getElementById('nouveauPosteMax').value.trim();\n"
    "    const max = maxTxt === '' ? null : parseInt(maxTxt, 10);\n"
    "    if (!nom) { alert('Donne un nom au poste.'); return; }\n"
    "    if (POSTES_CONFIG.some(p => p.nom.toLowerCase() === nom.toLowerCase())) { alert('Un poste porte déjà ce nom.'); return; }\n"
    "    if (isNaN(min) || min < 0 || (max !== null && (isNaN(max) || max < min))) { alert('Min / max invalides.'); return; }\n"
    "    const { error } = await sb.from('postes').insert({ nom, effectif_min: min, effectif_max: max, dans_planning: true });\n"
    "    if (error) { alert('Erreur : ' + error.message); return; }\n"
    "    document.getElementById('nouveauPosteNom').value = '';\n"
    "    document.getElementById('nouveauPosteMin').value = '0';\n"
    "    document.getElementById('nouveauPosteMax').value = '';\n"
    "    showToast(`Poste « ${nom} » ajouté.`);\n"
    "    await chargerPostes();\n"
    "  };\n"
    "\n"
    "  // Postes à montrer dans un planning : ceux « au planning », plus ceux qui ont\n"
    "  // déjà des affectations dans la semaine affichée (une semaine enregistrée ne change pas).\n"
    "  function postesDuPlanning(joursData) {\n"
    "    return POSTES_CONFIG.filter(p => p.dans_planning ||\n"
    "      (joursData || []).some(j => (j.assignments && j.assignments[p.nom] || []).length));\n"
    "  }\n"
    "\n"
    "  async function chargerBenevoles() {\n"
))

# 5. Proposition : uniquement les postes « au planning »
R.append((
    "        .filter(p => p && (p.max === null || assignments[p.nom].length < p.max));\n",
    "        .filter(p => p && p.dans_planning && (p.max === null || assignments[p.nom].length < p.max));\n"
))

# 6. Affichage : postes au planning + postes déjà utilisés dans la semaine
R.append((
    "    const postesAAfficher = filtrePoste ? POSTES_CONFIG.filter(p => p.nom === filtrePoste) : POSTES_CONFIG;\n",
    "    const postesAAfficher = filtrePoste ? POSTES_CONFIG.filter(p => p.nom === filtrePoste) : postesDuPlanning(joursData);\n"
))

# 7. Fiche bénévole : postes au planning, plus ceux déjà cochés (pour ne pas les perdre)
R.append((
    "    const selected = b ? b.postes : [];\n"
    "    POSTES.forEach(p => {\n"
    "      const label = document.createElement('label');\n"
    "      label.className = 'check-pill' + (selected.includes(p) ? ' checked' : '');\n"
    "      label.innerHTML = `<input type=\"checkbox\" value=\"${p}\" ${selected.includes(p) ? 'checked' : ''}> ${p}`;\n",
    "    const selected = b ? b.postes : [];\n"
    "    POSTES_CONFIG.filter(pc => pc.dans_planning || selected.includes(pc.nom)).forEach(pc => {\n"
    "      const p = pc.nom;\n"
    "      const label = document.createElement('label');\n"
    "      label.className = 'check-pill' + (selected.includes(p) ? ' checked' : '');\n"
    "      if (!pc.dans_planning) label.title = 'Poste retiré du planning (qualification conservée)';\n"
    "      label.innerHTML = `<input type=\"checkbox\" value=\"${p}\" ${selected.includes(p) ? 'checked' : ''}> ${p}${pc.dans_planning ? '' : ' (hors planning)'}`;\n"
))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    chemin = sys.argv[1]
    page = open(chemin, encoding="utf-8").read()
    if "postesDuPlanning" in page:
        sys.exit("Déjà appliqué : rien à faire.")
    manquants = [ancien[:80] for ancien, _ in R if page.count(ancien) != 1]
    if manquants:
        sys.exit("Repère(s) introuvable(s) ou en double, rien n'est modifié :\n  - " + "\n  - ".join(manquants))
    for ancien, nouveau in R:
        page = page.replace(ancien, nouveau, 1)
    shutil.copy(chemin, chemin + ".avant_postes")
    open(chemin, "w", encoding="utf-8").write(page)
    print(f"{len(R)} modifications appliquées à {chemin} (copie : {chemin}.avant_postes, à supprimer avant déploiement)")


if __name__ == "__main__":
    main()
