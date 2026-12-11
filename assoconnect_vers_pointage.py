#!/usr/bin/env python3
"""
Convertit un export AssoConnect (CSV) en un script SQL d'import pour le pointage.

Usage :
    python3 -I assoconnect_vers_pointage.py export_assoconnect.xlsx import_benevoles.sql [--essai]

Puis :
    psql "$SITE_DB" -v ON_ERROR_STOP=1 -f import_benevoles.sql

Le SQL crée, en une seule transaction (tout ou rien), pour chaque bénévole
ABSENT de la base (ni même email, ni même nom + prénom) :
  - sa fiche (benevoles) avec un numéro à 3 chiffres libre,
  - ses jours habituels (disponibilites),
  - ses postes qualifiés (benevole_postes), par correspondance du nom de poste.
Les bénévoles déjà présents sont ignorés : on peut relancer avec un export complet.
psql affiche qui est ajouté, combien existaient déjà, et les fonctions sans poste.
--essai : même chose mais termine par rollback (rien n'est enregistré).
"""
import csv
import random
import sys
import unicodedata

# --- Réglages ----------------------------------------------------------------
# Jours couverts par « Tous les jours » (1 = lundi … 6 = samedi)
TOUS_LES_JOURS = [1, 2, 3, 4, 5]
# Préfixes de fonctions AssoConnect qui correspondent à des postes du planning
# (« 3.1_Chauffeur », « 3.10_Tri »…). Les autres (1.x, 2.x) vont dans la note.
PREFIXES_POSTES = ("3.",)
# Fonctions AssoConnect rattachées à un poste qui porte un autre nom
# (clé en minuscules = libellé AssoConnect sans son code ; valeur = nom du poste)
ALIAS_POSTES = {
    "entrepôt/gestion des stocks": "Bureau",
    "saisie informatique": "Bureau",
}
JOURS = {"lundi": 1, "mardi": 2, "mercredi": 3, "jeudi": 4, "vendredi": 5, "samedi": 6}
TYPES = {"direction": "direction", "cadre": "cadre", "agent": "agent", "autre": "autre"}
# -------------------------------------------------------------------------------


def sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm(s):
    return sans_accents((s or "").strip()).lower()


def colonne(entetes, *debuts):
    """Trouve une colonne par le début de son nom (les en-têtes AssoConnect sont longs)."""
    for d in debuts:
        for e in entetes:
            if norm(e).startswith(norm(d)):
                return e
    return None


def libelle(valeur):
    """« 3.1_Chauffeur » -> « Chauffeur » ; « 7_Jeudi matin » -> « Jeudi matin »."""
    v = valeur.strip()
    return v.split("_", 1)[1].strip() if "_" in v else v


def morceaux(valeur):
    return [m.strip() for m in (valeur or "").split("|") if m.strip()]


def sql(v):
    if v is None or str(v).strip() == "":
        return "null"
    return "'" + str(v).strip().replace("'", "''") + "'"


def main():
    args = [a for a in sys.argv[1:] if a != "--essai"]
    essai = "--essai" in sys.argv[1:]
    if len(args) != 2:
        sys.exit(__doc__)
    entree, sortie = args

    if entree.lower().endswith((".xlsx", ".xlsm")):
        try:
            import openpyxl
        except ImportError:
            sys.exit("Pour lire un .xlsx : sudo apt install python3-openpyxl")
        feuille = openpyxl.load_workbook(entree, read_only=True, data_only=True).active
        def texte(c):
            if c is None:
                return ""
            if isinstance(c, float) and c.is_integer():
                return str(int(c))          # 22000.0 -> « 22000 »
            return str(c)
        rangs = [[texte(c) for c in rang] for rang in feuille.iter_rows(values_only=True)]
        entetes = [h.strip() for h in rangs[0]]
        lignes = [dict(zip(entetes, rang)) for rang in rangs[1:]]
    else:
        with open(entree, encoding="utf-8-sig", newline="") as f:
            echantillon = f.read(8192)
            f.seek(0)
            dialecte = csv.Sniffer().sniff(echantillon, delimiters=";,\t")
            lignes = list(csv.DictReader(f, dialect=dialecte))
    if not lignes:
        sys.exit("Fichier vide.")
    E = list(lignes[0].keys())

    C = {
        "nom": colonne(E, "Nom"),
        "prenom": colonne(E, "Prénom"),
        "email": colonne(E, "Email"),
        "mobile": colonne(E, "Téléphone mobile"),
        "fixe": colonne(E, "Téléphone fixe"),
        "rue": colonne(E, "Adresse"),
        "cp": colonne(E, "Code postal"),
        "ville": colonne(E, "Ville"),
        "distance": colonne(E, "Distance"),
        "categorie": colonne(E, "Catégorie"),
        "statut": colonne(E, "Statut"),
        "fonction": colonne(E, "Fonction"),
        "autre_fonction": colonne(E, "Si autre fonction"),
        "jours": colonne(E, "Jours de pr"),
        "permis": colonne(E, "Permis"),
    }
    manquantes = [k for k in ("nom", "prenom") if not C[k]]
    if manquantes:
        sys.exit(f"Colonnes introuvables : {manquantes}. En-têtes lus : {E}")

    val = lambda r, k: (r.get(C[k]) or "").strip() if C[k] else ""

    numeros = random.sample(range(100, 1000), 900)
    fiches, dispos, postes, alertes = [], [], [], []

    for i, r in enumerate(lignes, start=2):
        nom, prenom = val(r, "nom"), val(r, "prenom")
        if not nom and not prenom:
            continue
        qui = f"{prenom} {nom} (ligne {i})"
        numero = numeros.pop()

        # Catégorie (bénévole / salarié) d'après Statut et Catégorie
        statut_ac = norm(val(r, "statut"))
        cat_ac = val(r, "categorie")
        categorie = "salarie" if ("salari" in statut_ac or "salari" in norm(cat_ac)) else "benevole"
        if "autre" in statut_ac:
            alertes.append(f"{qui} : statut AssoConnect « Autre », importé comme bénévole")

        # Type d'activité (valorisation) : le premier de la liste
        types = [TYPES[norm(t)] for t in morceaux(cat_ac) if norm(t) in TYPES]
        type_activite = types[0] if (types and categorie == "benevole") else None
        if len(types) > 1:
            alertes.append(f"{qui} : catégorie « {cat_ac} », retenu « {type_activite} »")

        # Distance aller-retour
        distance = val(r, "distance").replace(",", ".")
        try:
            distance = f"{float(distance):g}" if distance else ""
        except ValueError:
            alertes.append(f"{qui} : distance illisible « {distance} », laissée vide")
            distance = ""

        # Jours habituels (le matin / l'après-midi est gardé dans la note)
        jours_libelles = [libelle(j) for j in morceaux(val(r, "jours"))]
        jours = set()
        for jl in jours_libelles:
            n = norm(jl)
            if n.startswith("tous les jours"):
                jours.update(TOUS_LES_JOURS)
            else:
                for nom_jour, num in JOURS.items():
                    if n.startswith(nom_jour):
                        jours.add(num)
                        break
                else:
                    alertes.append(f"{qui} : jour non reconnu « {jl} »")
        for j in sorted(jours):
            dispos.append((numero, j))

        # Fonctions : 3.x -> postes qualifiés ; autres -> note
        fonctions = morceaux(val(r, "fonction"))
        autres_fonctions = []
        for fct in fonctions:
            if fct.startswith(PREFIXES_POSTES):
                nom_poste = libelle(fct)
                postes.append((numero, ALIAS_POSTES.get(nom_poste.lower(), nom_poste)))
            else:
                autres_fonctions.append(libelle(fct))
        if val(r, "autre_fonction"):
            autres_fonctions.append(val(r, "autre_fonction"))

        # Téléphone : Excel supprime parfois le 0 initial (611223344 -> 0611223344)
        telephone = (val(r, "mobile") or val(r, "fixe")).replace(" ", "").replace(".", "")
        if telephone.isdigit() and len(telephone) == 9:
            telephone = "0" + telephone

        permis = val(r, "permis")
        if any(libelle(f) == "Chauffeur" for f in fonctions) and "B" not in morceaux(permis):
            alertes.append(f"{qui} : fonction Chauffeur mais permis « {permis or 'non renseigné'} »")

        note = []
        if autres_fonctions:
            note.append("Fonctions : " + ", ".join(autres_fonctions))
        if jours_libelles:
            note.append("Présence : " + ", ".join(jours_libelles))
        if permis:
            note.append("Permis : " + permis.replace("|", ", "))

        fiches.append({
            "numero": numero, "nom": nom, "prenom": prenom, "statut": "actif",
            "categorie": categorie, "type_activite": type_activite,
            "distance_km": distance, "rue": val(r, "rue"), "code_postal": val(r, "cp"),
            "ville": val(r, "ville"), "telephone": telephone,
            "email": val(r, "email").lower(), "note": " · ".join(note),
        })

    # --- Écriture du SQL -------------------------------------------------------
    # Un bénévole déjà présent en base (même email, ou même nom + prénom) est ignoré :
    # le script peut donc être relancé avec un export complet sans créer de doublons.
    # Le numéro à 3 chiffres est tiré parmi les numéros libres, côté base.
    cols = ["nom", "prenom", "statut", "categorie", "type_activite", "distance_km",
            "rue", "code_postal", "ville", "telephone", "email", "note"]
    jours_par_num = {}
    for n, j in dispos:
        jours_par_num.setdefault(n, []).append(j)
    postes_par_num = {}
    for n, p in postes:
        postes_par_num.setdefault(n, []).append(p.strip().lower())
    tous_postes = sorted({p for _, p in postes})

    with open(sortie, "w", encoding="utf-8") as out:
        out.write("-- Import des bénévoles depuis AssoConnect (généré par assoconnect_vers_pointage.py)\n")
        out.write("-- Ne crée que les bénévoles absents de la base ; relançable sans doublon.\n")
        out.write("begin;\n\n")
        out.write("do $import$\ndeclare\n  v_id public.benevoles.id%type;\n  v_num int;\n"
                  "  nb_ajoutes int := 0;\n  nb_existants int := 0;\nbegin\n")
        for p in tous_postes:
            out.write(f"  if not exists (select 1 from public.postes where lower(trim(nom)) = lower(trim({sql(p)}))) then\n"
                      f"    raise notice 'Fonction sans poste correspondant : %', {sql(p)};\n  end if;\n")
        for f in fiches:
            email = f["email"]
            cond_email = (f"(lower(email) = {sql(email)}) or " if email else "")
            out.write(f"\n  -- {f['prenom']} {f['nom']}\n")
            out.write(f"  if exists (select 1 from public.benevoles where {cond_email}"
                      f"(lower(trim(nom)) = lower(trim({sql(f['nom'])})) and lower(trim(prenom)) = lower(trim({sql(f['prenom'])})))) then\n"
                      f"    nb_existants := nb_existants + 1;\n  else\n")
            out.write("    select n into v_num from generate_series(100, 999) n\n"
                      "      where not exists (select 1 from public.benevoles b where b.numero = n)\n"
                      "      order by random() limit 1;\n")
            out.write(f"    insert into public.benevoles (numero, {', '.join(cols)})\n"
                      f"      values (v_num, {', '.join(sql(f[c]) for c in cols)})\n"
                      f"      returning id into v_id;\n")
            jours = jours_par_num.get(f["numero"], [])
            if jours:
                out.write("    insert into public.disponibilites (benevole_id, jour_semaine) values "
                          + ", ".join(f"(v_id, {j})" for j in jours) + ";\n")
            pts = postes_par_num.get(f["numero"], [])
            if pts:
                out.write("    insert into public.benevole_postes (benevole_id, poste_id)\n"
                          "      select v_id, p.id from public.postes p where lower(trim(p.nom)) in ("
                          + ", ".join(sql(p) for p in sorted(set(pts))) + ")\n"
                          "      on conflict do nothing;\n")
            out.write(f"    nb_ajoutes := nb_ajoutes + 1;\n"
                      f"    raise notice 'Ajouté : % % (n° %)', {sql(f['prenom'])}, {sql(f['nom'])}, v_num;\n"
                      f"  end if;\n")
        out.write("\n  raise notice '% bénévole(s) ajouté(s), % déjà présent(s).', nb_ajoutes, nb_existants;\n"
                  "end\n$import$;\n\n")
        out.write("rollback;  -- ESSAI : rien n'est enregistré\n" if essai else "commit;\n")

    print(f"{len(fiches)} fiche(s) dans l'export -> {sortie}" + ("  (mode essai : rollback)" if essai else ""))
    print("Colonnes reconnues :", {k: v for k, v in C.items() if v})
    if alertes:
        print(f"\n{len(alertes)} point(s) à vérifier :")
        for a in alertes:
            print("  -", a)


if __name__ == "__main__":
    main()
