import os

import requests
import streamlit as st

# Adresse de l'API (modifiable par variable d'environnement)
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")
PAGE_SIZE = 20

st.set_page_config(page_title="Game Suggestion", layout="wide")

# Le premier appel d'explication charge le modèle : environ 1 minute sur le portable
TIMEOUT_EXPLICATION = 130

# Mémoire de la session : le jeton JWT et le pseudo restent tant que l'onglet est ouvert
if "jeton" not in st.session_state:
    st.session_state["jeton"] = None
    st.session_state["pseudo"] = None
    st.session_state["message"] = None

# Les critères de la page Mon compte : (libellé affiché, nom du champ dans l'API, valeurs possibles)
CRITERES = [
    ("Difficulté", "difficulty", ["bas", "moyen", "haut"]),
    ("Exécution", "execution", ["bas", "moyen", "haut"]),
    ("Part de hasard", "randomness", ["bas", "moyen", "haut"]),
    ("Glitchs", "glitchness", ["bas", "moyen", "haut"]),
    ("Durée", "duration", ["court", "moyen", "long"]),
    ("Dimension", "dimension", ["2D", "2.5D", "3D"]),
]
PAS_DE_PREFERENCE = "Pas de préférence"

# Textes d'aide des listes de choix (par défaut Streamlit écrit « Choose an option » en anglais)
TEXTE_AIDE_CHOIX = "Choisis une option"
TEXTE_AIDE_STYLES = "Choisis un ou plusieurs styles"

# Choix possibles pour noter un jeu ; « Jamais joué » n'envoie aucune note
JAMAIS_JOUE = "Jamais joué"
CHOIX_NOTE = [JAMAIS_JOUE, "1", "2", "3", "4", "5"]

# Les colonnes du formulaire « Noter des jeux » : (groupe renvoyé par l'API, titre affiché).
# Les autres jeux déjà notés (groupe deja_note) s'affichent dans une fenêtre à part.
SECTIONS_NOTES = [
    ("fixe", "Jeux connus"),
    ("aleatoire", "Tirés au sort (les moins notés sortent plus souvent)"),
]


@st.cache_data(ttl=60)
def fetch_games(q, page):
    # Appelle GET /games ; renvoie (données, message d'erreur)
    params = {"limit": PAGE_SIZE, "offset": (page - 1) * PAGE_SIZE}
    if q:
        params["q"] = q
    try:
        response = requests.get(API_BASE_URL + "/games", params=params, timeout=5)
        response.raise_for_status()
        return response.json(), None
    except requests.RequestException:
        return None, "L'API est injoignable. Vérifie qu'elle tourne (uvicorn main:app)."


def games_to_rows(games):
    rows = []
    for game in games:
        rows.append(
            {
                "Jeu": game["name"],
                "Durée (min)": game["length_minutes"],
                "Dimension": game["dimension"],
                "Difficulté": game["difficulty"],
                "Exécution": game["execution"],
                "Aléatoire": game["randomness"],
                "Glitchs": game["glitchness"],
                "Styles": ", ".join(game["styles"]),
            }
        )
    return rows


def page_home():
    st.subheader("Bienvenue !")
    st.write("Parcours le catalogue de jeux de speedrun dans l'onglet Catalogue.")


def page_catalogue():
    st.subheader("Catalogue")
    q = st.text_input("Rechercher un jeu")
    page = st.number_input("Page", min_value=1, value=1, step=1)

    data, error = fetch_games(q, int(page))
    if error:
        st.error(error)
        return

    st.caption(str(data["total"]) + " jeu(x) trouvé(s)")
    if len(data["items"]) == 0:
        st.info("Aucun jeu à afficher pour cette page.")
        return
    st.dataframe(games_to_rows(data["items"]), hide_index=True)


def page_connexion():
    st.subheader("Connexion")

    # Message laissé par une autre page (par exemple : session expirée)
    if st.session_state["message"] is not None:
        st.warning(st.session_state["message"])
        st.session_state["message"] = None

    onglet_connexion, onglet_inscription = st.tabs(["Se connecter", "Créer un compte"])

    with onglet_connexion:
        with st.form("formulaire_connexion"):
            pseudo = st.text_input("Pseudo")
            mot_de_passe = st.text_input("Mot de passe", type="password")
            envoye = st.form_submit_button("Se connecter")
        if envoye:
            try:
                reponse = requests.post(
                    API_BASE_URL + "/auth/login",
                    json={"user_name": pseudo, "password": mot_de_passe},
                    timeout=5,
                )
            except requests.RequestException:
                st.error("L'API est injoignable. Vérifie qu'elle tourne (uvicorn main:app).")
                return
            if reponse.status_code == 200:
                st.session_state["jeton"] = reponse.json()["access_token"]
                st.session_state["pseudo"] = pseudo
                st.rerun()
            else:
                st.error("Pseudo ou mot de passe incorrect.")

    with onglet_inscription:
        with st.form("formulaire_inscription"):
            nouveau_pseudo = st.text_input("Pseudo (3 caractères minimum)")
            nouveau_mot_de_passe = st.text_input("Mot de passe (8 caractères minimum)", type="password")
            cree = st.form_submit_button("Créer mon compte")
        if cree:
            try:
                reponse = requests.post(
                    API_BASE_URL + "/auth/register",
                    json={"user_name": nouveau_pseudo, "password": nouveau_mot_de_passe},
                    timeout=5,
                )
            except requests.RequestException:
                st.error("L'API est injoignable. Vérifie qu'elle tourne (uvicorn main:app).")
                return
            if reponse.status_code == 201:
                st.success("Compte créé. Tu peux te connecter dans l'onglet « Se connecter ».")
            elif reponse.status_code == 422:
                st.error("Pseudo ou mot de passe trop court.")
            else:
                st.error("Inscription refusée (code " + str(reponse.status_code) + "). Ce pseudo est peut-être déjà pris.")


def page_recommandations():
    st.subheader("Mes recommandations")

    entetes = {"Authorization": "Bearer " + st.session_state["jeton"]}

    try:
        reponse = requests.get(API_BASE_URL + "/recommendations", headers=entetes, timeout=10)
    except requests.RequestException:
        st.error("L'API est injoignable. Vérifie qu'elle tourne (uvicorn main:app).")
        return

    # 401 : le jeton a expiré, on oublie la session
    if reponse.status_code == 401:
        st.session_state["jeton"] = None
        st.session_state["pseudo"] = None
        st.session_state["message"] = "Ta session a expiré. Reconnecte-toi."
        st.rerun()
    if reponse.status_code != 200:
        st.error("Impossible de charger les recommandations (code " + str(reponse.status_code) + ").")
        return

    recommandations = reponse.json()
    if len(recommandations) == 0:
        st.info("Aucune recommandation pour l'instant : renseigne d'abord tes goûts.")
        return

    # Recommandations tirées des goûts seulement : on invite à noter des jeux
    if recommandations[0]["source"] == "preferences":
        st.info(
            "Ces recommandations viennent de tes goûts. Note quelques jeux dans « Noter des jeux » : "
            "après le prochain entraînement du modèle, elles seront personnalisées."
        )

    # Tableau des jeux recommandés
    lignes = []
    noms = []
    for reco in recommandations:
        if reco["source"] == "svd":
            origine = "d'après tes notes"
        else:
            origine = "d'après tes goûts"
        lignes.append(
            {
                "Jeu": reco["game_name"],
                "Note prédite (sur 5)": round(reco["predicted_rating"], 1),
                "Calculée": origine,
            }
        )
        noms.append(reco["game_name"])
    st.dataframe(lignes, hide_index=True)

    # Explication d'un jeu choisi
    nom_choisi = st.selectbox(
        "Choisis un jeu pour savoir pourquoi il t'est recommandé", noms, placeholder=TEXTE_AIDE_CHOIX
    )
    if st.button("Pourquoi ce jeu ?"):
        id_choisi = None
        for reco in recommandations:
            if reco["game_name"] == nom_choisi:
                id_choisi = reco["game_id"]

        with st.spinner("Le modèle rédige l'explication... (jusqu'à une minute au premier appel)"):
            try:
                reponse = requests.get(
                    API_BASE_URL + "/recommendations/" + str(id_choisi) + "/explanation",
                    headers=entetes,
                    timeout=TIMEOUT_EXPLICATION,
                )
            except requests.RequestException:
                st.error("L'explication a pris trop de temps, ou l'API ne répond plus.")
                return

        if reponse.status_code == 503:
            st.error("Le service d'explication est indisponible (Ollama ne répond pas). Réessaie dans un instant.")
        elif reponse.status_code != 200:
            st.error("Impossible d'obtenir l'explication (code " + str(reponse.status_code) + ").")
        else:
            st.markdown("**" + nom_choisi + "**")
            st.write(reponse.json()["explanation"])


@st.dialog("Tes autres jeux notés")
def fenetre_autres_notes(jeux_notes, entetes):
    # Fenêtre modale : les jeux tirés au sort que le joueur a déjà notés, avec leur propre enregistrement
    st.caption("Modifie une note, ou remets « Jamais joué » pour la retirer.")
    with st.form("formulaire_autres_notes"):
        choix = {}
        for jeu in jeux_notes:
            choix[jeu["game_id"]] = st.selectbox(
                jeu["game_name"],
                CHOIX_NOTE,
                index=CHOIX_NOTE.index(str(jeu["rating"])),
                key="autre_" + str(jeu["game_id"]),
                placeholder=TEXTE_AIDE_CHOIX,
            )
        envoye = st.form_submit_button("Enregistrer")

    if envoye:
        # On n'envoie que les notes qui ont changé
        notes = []
        for jeu in jeux_notes:
            valeur = choix[jeu["game_id"]]
            if valeur == JAMAIS_JOUE:
                notes.append({"game_id": jeu["game_id"], "rating": None})
            elif int(valeur) != jeu["rating"]:
                notes.append({"game_id": jeu["game_id"], "rating": int(valeur)})
        if len(notes) == 0:
            st.info("Aucune note modifiée.")
            return
        try:
            reponse = requests.post(
                API_BASE_URL + "/notes",
                json={"source": "onboarding", "notes": notes},
                headers=entetes,
                timeout=5,
            )
        except requests.RequestException:
            st.error("L'API est injoignable. Vérifie qu'elle tourne (uvicorn main:app).")
            return
        if reponse.status_code == 401:
            st.session_state["jeton"] = None
            st.session_state["pseudo"] = None
            st.session_state["message"] = "Ta session a expiré. Reconnecte-toi."
            st.rerun()
        if reponse.status_code == 201:
            # On recharge la page : la fenêtre se ferme et les listes sont mises à jour
            st.session_state["jeux_a_noter"] = None
            st.rerun()
        else:
            st.error("Enregistrement refusé (code " + str(reponse.status_code) + ").")


def page_noter():
    st.subheader("Noter des jeux")
    st.write(
        "Note les jeux que tu connais, de 1 (pas aimé) à 5 (adoré). Laisse « Jamais joué » pour les autres. "
        "Tes recommandations en tiennent compte dès l'enregistrement."
    )

    entetes = {"Authorization": "Bearer " + st.session_state["jeton"]}

    # Le tirage est gardé en mémoire de session (sinon il changerait à chaque clic),
    # et refait si un autre joueur se connecte dans le même navigateur
    if (
        st.session_state.get("jeux_a_noter") is None
        or st.session_state.get("jeux_a_noter_pour") != st.session_state["pseudo"]
    ):
        try:
            reponse = requests.get(API_BASE_URL + "/onboarding/jeux", headers=entetes, timeout=5)
        except requests.RequestException:
            st.error("L'API est injoignable. Vérifie qu'elle tourne (uvicorn main:app).")
            return
        if reponse.status_code == 401:
            st.session_state["jeton"] = None
            st.session_state["pseudo"] = None
            st.session_state["message"] = "Ta session a expiré. Reconnecte-toi."
            st.rerun()
        if reponse.status_code != 200:
            st.error("Impossible de charger les jeux à noter (code " + str(reponse.status_code) + ").")
            return
        st.session_state["jeux_a_noter"] = reponse.json()
        st.session_state["jeux_a_noter_pour"] = st.session_state["pseudo"]
    jeux = st.session_state["jeux_a_noter"]

    # Gauche : le formulaire (jeux connus | tirés au sort) ; droite : une colonne étroite avec les boutons
    gauche, droite = st.columns([4, 1])

    with droite:
        if st.button("Proposer d'autres jeux tirés au sort"):
            st.session_state["jeux_a_noter"] = None
            st.rerun()
        autres_notes = []
        for jeu in jeux:
            if jeu["groupe"] == "deja_note":
                autres_notes.append(jeu)
        if len(autres_notes) > 0:
            if st.button("Tes autres jeux notés (" + str(len(autres_notes)) + ")"):
                fenetre_autres_notes(autres_notes, entetes)
        else:
            st.caption("Les jeux tirés au sort que tu notes apparaîtront ici.")

    with gauche:
        with st.form("formulaire_notes"):
            choix = {}
            colonnes = st.columns(2)
            for numero in range(len(SECTIONS_NOTES)):
                groupe, titre = SECTIONS_NOTES[numero]
                with colonnes[numero]:
                    st.markdown("**" + titre + "**")
                    for jeu in jeux:
                        if jeu["groupe"] != groupe:
                            continue
                        # On démarre sur la note déjà enregistrée, sinon sur « Jamais joué »
                        position = 0
                        if jeu["rating"] is not None:
                            position = CHOIX_NOTE.index(str(jeu["rating"]))
                        choix[jeu["game_id"]] = st.selectbox(
                            jeu["game_name"],
                            CHOIX_NOTE,
                            index=position,
                            key="choix_" + str(jeu["game_id"]),
                            placeholder=TEXTE_AIDE_CHOIX,
                        )
            envoye = st.form_submit_button("Enregistrer mes notes")

    if envoye:
        notes = []
        for jeu in jeux:
            # Seuls les jeux affichés dans ce formulaire (les autres passent par la fenêtre à part)
            if jeu["game_id"] not in choix:
                continue
            valeur = choix[jeu["game_id"]]
            if valeur != JAMAIS_JOUE:
                notes.append({"game_id": jeu["game_id"], "rating": int(valeur)})
            elif jeu["rating"] is not None:
                # Noté avant, « Jamais joué » maintenant : on demande à retirer la note
                notes.append({"game_id": jeu["game_id"], "rating": None})
        if len(notes) == 0:
            st.warning("Tu n'as noté aucun jeu.")
            return
        try:
            reponse = requests.post(
                API_BASE_URL + "/notes",
                json={"source": "onboarding", "notes": notes},
                headers=entetes,
                timeout=5,
            )
        except requests.RequestException:
            st.error("L'API est injoignable. Vérifie qu'elle tourne (uvicorn main:app).")
            return
        if reponse.status_code == 401:
            st.session_state["jeton"] = None
            st.session_state["pseudo"] = None
            st.session_state["message"] = "Ta session a expiré. Reconnecte-toi."
            st.rerun()
        if reponse.status_code == 201:
            resultat = reponse.json()
            message = str(resultat["notes_enregistrees"]) + " note(s) enregistrée(s)"
            if resultat["notes_retirees"] > 0:
                message += ", " + str(resultat["notes_retirees"]) + " retirée(s)"
            st.success(message + ". Merci !")
            # Au prochain affichage : les jeux tirés et notés passent dans « Tes autres jeux notés »
            st.session_state["jeux_a_noter"] = None
        else:
            st.error("Enregistrement refusé (code " + str(reponse.status_code) + ").")


def page_compte():
    st.subheader("Mon compte")
    st.caption("On ne garde que ton pseudo et tes goûts : pas d'e-mail ni d'autre donnée personnelle.")

    entetes = {"Authorization": "Bearer " + st.session_state["jeton"]}

    # On lit les préférences actuelles et la liste des styles
    try:
        reponse_prefs = requests.get(API_BASE_URL + "/preferences", headers=entetes, timeout=5)
        reponse_styles = requests.get(API_BASE_URL + "/styles", timeout=5)
    except requests.RequestException:
        st.error("L'API est injoignable. Vérifie qu'elle tourne (uvicorn main:app).")
        return

    if reponse_prefs.status_code == 401:
        st.session_state["jeton"] = None
        st.session_state["pseudo"] = None
        st.session_state["message"] = "Ta session a expiré. Reconnecte-toi."
        st.rerun()
    if reponse_prefs.status_code == 200:
        preferences = reponse_prefs.json()
    elif reponse_prefs.status_code == 404:
        preferences = {}
    else:
        st.error("Impossible de lire tes préférences (code " + str(reponse_prefs.status_code) + ").")
        return
    if reponse_styles.status_code != 200:
        st.error("Impossible de lire la liste des styles (code " + str(reponse_styles.status_code) + ").")
        return
    tous_les_styles = reponse_styles.json()

    # Styles déjà choisis (on garde seulement ceux qui existent encore)
    styles_actuels = []
    for style in preferences.get("styles", []):
        if style in tous_les_styles:
            styles_actuels.append(style)

    with st.form("formulaire_preferences"):
        styles_choisis = st.multiselect(
            "Styles que tu aimes", tous_les_styles, default=styles_actuels, placeholder=TEXTE_AIDE_STYLES
        )

        # Une liste de choix par critère ; la première option veut dire « pas de préférence »
        choix = {}
        for libelle, champ, valeurs in CRITERES:
            options = [PAS_DE_PREFERENCE]
            for valeur in valeurs:
                options.append(valeur)
            position = 0
            valeur_actuelle = preferences.get(champ)
            if valeur_actuelle in valeurs:
                position = valeurs.index(valeur_actuelle) + 1
            choix[champ] = st.selectbox(libelle, options, index=position, placeholder=TEXTE_AIDE_CHOIX)

        envoye = st.form_submit_button("Enregistrer mes préférences")

    if envoye:
        donnees = {"styles": styles_choisis}
        for _libelle, champ, _valeurs in CRITERES:
            if choix[champ] == PAS_DE_PREFERENCE:
                donnees[champ] = None
            else:
                donnees[champ] = choix[champ]
        try:
            reponse = requests.put(API_BASE_URL + "/preferences", json=donnees, headers=entetes, timeout=5)
        except requests.RequestException:
            st.error("L'API est injoignable. Vérifie qu'elle tourne (uvicorn main:app).")
            return
        if reponse.status_code == 200:
            st.success("Préférences enregistrées. Tes recommandations en tiennent compte.")
        else:
            st.error("Enregistrement refusé (code " + str(reponse.status_code) + ").")


st.title("GameSuggestion")
st.markdown("Découvre tes prochains jeux préférés")

# Pas connecté : seul l'écran de connexion s'affiche, le reste de la page n'est pas exécuté
if st.session_state["jeton"] is None:
    page_connexion()
    st.stop()

with st.sidebar:
    st.header("Navigation")
    page_name = st.radio("Aller à", ["Accueil", "Catalogue", "Recommandations", "Noter des jeux", "Mon compte"])
    st.caption("Connecté : " + st.session_state["pseudo"])
    if st.button("Se déconnecter"):
        st.session_state["jeton"] = None
        st.session_state["pseudo"] = None
        st.rerun()

if page_name == "Accueil":
    page_home()
elif page_name == "Catalogue":
    page_catalogue()
elif page_name == "Recommandations":
    page_recommandations()
elif page_name == "Noter des jeux":
    page_noter()
else:
    page_compte()
