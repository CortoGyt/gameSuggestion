# Patch lint : corrige à la main les 6 avertissements que ruff ne corrige pas tout seul.
# À lancer depuis la racine du projet : python patch_lint_restants.py

# (fichier, texte actuel, texte corrigé)
CORRECTIONS = [
    # Variable de boucle non utilisée : le _ devant le nom dit « volontairement ignorée »
    (
        "api/routes/recommendations.py",
        "    for game_id, note in couples:\n",
        "    for game_id, _note in couples:\n",
    ),
    (
        "frontend/app.py",
        "        for libelle, champ, valeurs in CRITERES:\n            if choix[champ] == PAS_DE_PREFERENCE:\n",
        "        for _libelle, champ, _valeurs in CRITERES:\n            if choix[champ] == PAS_DE_PREFERENCE:\n",
    ),
    (
        "tests/test_svd.py",
        "    for game_id, note in recommandes:\n",
        "    for game_id, _note in recommandes:\n",
    ),
    # Paramètre gardé exprès : les appels existants passent le nom du critère
    (
        "ingestion/evaluate_labelling.py",
        "def scale_for(key: str) -> list:\n",
        "def scale_for(key: str) -> list:  # noqa: ARG001 (paramètre gardé pour les appels existants)\n",
    ),
    # Variable jamais utilisée : reste d'une ancienne version du script
    (
        "ingestion/label_games_scores.py",
        "        scores = {}\n        seconds_total = 0.0\n",
        "        scores = {}\n",
    ),
]

# On vérifie tout avant d'écrire quoi que ce soit
contenus = {}
for chemin, ancien, nouveau in CORRECTIONS:
    if chemin not in contenus:
        with open(chemin, encoding="utf-8") as fichier:
            contenus[chemin] = fichier.read()
    nombre = contenus[chemin].count(ancien)
    if nombre != 1:
        raise SystemExit("Arrêt : texte trouvé " + str(nombre) + " fois dans " + chemin + " : " + ancien.strip())
    contenus[chemin] = contenus[chemin].replace(ancien, nouveau)

for chemin in contenus:
    with open(chemin, "w", encoding="utf-8") as fichier:
        fichier.write(contenus[chemin])
    print(chemin + " corrigé")
