#!/usr/bin/env python3
"""
Prévient l'opérateur qu'un planning enregistré est figé :
  1. le badge « Planning enregistré » le précise ;
  2. quand on retire un jour habituel sur une fiche, un message rappelle de retirer
     la personne à la main des plannings déjà enregistrés.

Usage :  python3 -I patch_info_planning.py ~/Kiosque_pointage/Dossier_netlify/index.html
Une copie index.html.avant_info_planning est faite. Rien n'est modifié si un repère manque.
"""
import shutil
import sys

REMPLACEMENTS = [
    # 0. Bulles d'aide sur les boutons du planning
    ('<button class="btn-cancel hidden" id="btnRegenererPlanning">Régénérer une proposition</button>',
     '<button class="btn-cancel hidden" id="btnRegenererPlanning" title="Recalcule toute la semaine à partir des '
     'fiches actuelles (jours habituels, postes, absences). Les retouches faites à la main sur cette semaine seront '
     'perdues. Rien n\'est enregistré tant que vous ne cliquez pas sur « Enregistrer ce planning ».">'
     'Régénérer une proposition</button>'),
    ('<button class="btn-save hidden" id="btnEnregistrerPlanning">Enregistrer ce planning</button>',
     '<button class="btn-save hidden" id="btnEnregistrerPlanning" title="Fige la semaine telle qu\'affichée. '
     'Ensuite, un changement sur une fiche (jours, postes) ne la modifie plus : seules les absences déclarées '
     'retirent automatiquement une personne.">Enregistrer ce planning</button>'),

    # 1. Badge du planning enregistré
    ("✓ Planning enregistré — clique un nom pour le remplacer",
     "✓ Planning enregistré, donc figé : un changement de jours habituels ou de postes "
     "sur une fiche ne le modifie pas — clique un nom pour le remplacer"),

    # 2. Rappel à l'enregistrement d'une fiche dont on a retiré des jours
    ("    document.getElementById('overlay').classList.remove('open');\n"
     "    showToast(editingId === null ? 'Bénévole ajouté.' : 'Fiche mise à jour.');\n",
     "    // Jours habituels retirés : les plannings déjà enregistrés ne sont pas modifiés\n"
     "    if (editingId !== null) {\n"
     "      const ancienne = benevoles.find(b => b.id === editingId);\n"
     "      const retires = ((ancienne && ancienne.jours) || []).filter(j => !joursChoisis.includes(j));\n"
     "      if (retires.length) {\n"
     "        alert(`Jours habituels retirés : ${retires.map(j => JOUR_NOM_COMPLET[j] || j).join(', ')}.\\n\\n`"
     " +\n"
     "          `Les plannings déjà enregistrés ne changent pas. Si ${data.prenom} ${data.nom} y figure encore `"
     " +\n"
     "          `un de ces jours, retire-le à la main dans l'onglet Planning (clic sur son nom → « — vide — »).`);\n"
     "      }\n"
     "    }\n\n"
     "    document.getElementById('overlay').classList.remove('open');\n"
     "    showToast(editingId === null ? 'Bénévole ajouté.' : 'Fiche mise à jour.');\n"),
]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    chemin = sys.argv[1]
    page = open(chemin, encoding="utf-8").read()
    if "Jours habituels retirés" in page:
        sys.exit("Déjà appliqué : rien à faire.")
    manquants = [ancien[:70] for ancien, _ in REMPLACEMENTS if page.count(ancien) != 1]
    if manquants:
        sys.exit("Repère(s) introuvable(s) ou en double, rien n'est modifié :\n  - " + "\n  - ".join(manquants))
    for ancien, nouveau in REMPLACEMENTS:
        page = page.replace(ancien, nouveau, 1)
    shutil.copy(chemin, chemin + ".avant_info_planning")
    open(chemin, "w", encoding="utf-8").write(page)
    print(f"{len(REMPLACEMENTS)} modifications appliquées à {chemin} (copie : {chemin}.avant_info_planning)")


if __name__ == "__main__":
    main()
