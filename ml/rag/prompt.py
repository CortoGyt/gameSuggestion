"""Construit le prompt d'explication d'une recommandation (partie "RAG").

On donne au modèle : les infos du jeu, les goûts du joueur et quelques extraits de textes du jeu
retrouvés dans ChromaDB. On lui demande de n'utiliser QUE ces informations.
"""


def decrire_liste(valeurs):
    if len(valeurs) == 0:
        return "non précisé"
    return ", ".join(valeurs)


def construire_prompt(jeu, preferences, extraits):
    # jeu : {"nom", "styles", "difficulte", "hasard"} ; preferences : {"styles", "difficulte", "hasard"}
    lignes = []
    lignes.append("Tu présentes à un joueur un jeu qui lui est recommandé.")
    lignes.append("")
    lignes.append("Jeu : " + jeu["nom"])
    lignes.append("Styles du jeu : " + decrire_liste(jeu["styles"]))
    lignes.append("Difficulté du jeu : " + (jeu["difficulte"] or "non précisée"))
    lignes.append("Part de hasard du jeu : " + (jeu["hasard"] or "non précisée"))
    lignes.append("")
    lignes.append("Goûts du joueur")
    lignes.append("Styles aimés : " + decrire_liste(preferences["styles"]))
    lignes.append("Difficulté préférée : " + (preferences["difficulte"] or "non précisée"))
    lignes.append("Part de hasard préférée : " + (preferences["hasard"] or "non précisée"))
    lignes.append("")
    lignes.append("Comparaison entre le jeu et les goûts du joueur")

    # Styles : on cherche les styles du jeu que le joueur aime aussi
    styles_communs = []
    for style in jeu["styles"]:
        if style in preferences["styles"]:
            styles_communs.append(style)
    if len(preferences["styles"]) == 0:
        lignes.append("Styles : impossible à comparer")
    elif len(styles_communs) > 0:
        lignes.append("Styles en commun : " + decrire_liste(styles_communs) + " -> ça correspond")
    else:
        lignes.append("Styles en commun : aucun -> ça ne correspond pas")

    # Difficulté : on compare le niveau du jeu et le niveau préféré
    if preferences["difficulte"] is None or jeu["difficulte"] is None:
        lignes.append("Difficulté : impossible à comparer")
    elif preferences["difficulte"] == jeu["difficulte"]:
        lignes.append("Difficulté : ça correspond")
    else:
        lignes.append("Difficulté : ça ne correspond pas (le joueur préfère "
                      + preferences["difficulte"] + ", le jeu est " + jeu["difficulte"] + ")")

    # Hasard : même chose
    if preferences["hasard"] is None or jeu["hasard"] is None:
        lignes.append("Part de hasard : impossible à comparer")
    elif preferences["hasard"] == jeu["hasard"]:
        lignes.append("Part de hasard : ça correspond")
    else:
        lignes.append("Part de hasard : ça ne correspond pas (le joueur préfère "
                      + preferences["hasard"] + ", le jeu est " + jeu["hasard"] + ")")
    lignes.append("")
    lignes.append("Extraits de textes sur le jeu (en anglais) :")
    if len(extraits) == 0:
        lignes.append("(aucun extrait disponible)")
    for extrait in extraits:
        lignes.append("- " + extrait)
    lignes.append("")
    lignes.append(
        "Écris en français, en tutoyant le joueur, 3 phrases maximum, sans phrase d'introduction. "
        "Appuie-toi sur la partie Comparaison : cite ce qui correspond, et dis franchement ce qui ne correspond pas. "
        "N'attribue au joueur aucun goût absent de la partie Goûts du joueur. "
        "Les styles, la difficulté et le hasard du jeu sont UNIQUEMENT ceux écrits dans la partie Jeu. "
        "Utilise uniquement les informations ci-dessus et n'invente rien. "
        "S'il n'y a aucun extrait, ne décris pas le jeu au-delà de la partie Jeu et dis que les textes manquent."
    )
    return "\n".join(lignes)
