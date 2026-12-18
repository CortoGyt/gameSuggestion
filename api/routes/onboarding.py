"""Onboarding des nouveaux utilisateurs : quelques jeux connus à noter, puis l'enregistrement des notes.
Les notes servent au SVD au prochain entraînement (python -m ml.svd.train).
Route réservée à l'admin : statistiques des notes.
"""

import random
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from api.database import get_db
from api.routes.recommendations import charger_modele
from api.security import utilisateur_courant
from ml.svd.model import SvdModel

router = APIRouter()

# Jeux toujours proposés, écrits par nom : les id changent à chaque reset_games, pas les noms.
# Choisis pour couvrir bas / moyen / haut sur chaque axe et des styles variés.
JEUX_FIXES = [
    "Super Mario World",
    "Celeste",
    "Hollow Knight",
    "The Legend of Zelda: Ocarina of Time",
    "Dark Souls",
    "The Witcher 3: Wild Hunt",
    "Pokémon Red",
    "Undertale",
    "Doom",
    "Resident Evil 4",
    "Minecraft",
    "Slay the Spire",
    "Pac-Man",
    "Mario Kart 8 Deluxe",
    "Super Smash Bros. Melee",
]

# Nombre de jeux tirés au sort en plus des jeux fixes
NB_JEUX_ALEATOIRES = 15


class JeuOnboardingOut(BaseModel):
    game_id: int
    game_name: str
    rating: int | None = None  # note déjà donnée par le joueur ; None s'il ne l'a pas noté
    groupe: Literal["fixe", "deja_note", "aleatoire"]  # place du jeu dans la page


class UneNoteIn(BaseModel):
    game_id: int
    rating: int | None = Field(default=None, ge=1, le=5)  # None = « Jamais joué » : on retire la note


class EnvoiNotesIn(BaseModel):
    source: Literal["onboarding", "interaction"]
    notes: list[UneNoteIn] = Field(max_length=400)  # au plus un par jeu du catalogue


class NotesOut(BaseModel):
    notes_enregistrees: int
    notes_retirees: int


class StatsOut(BaseModel):
    utilisateurs_reels: int
    utilisateurs_synthetiques: int
    notes_onboarding: int
    notes_interaction: int
    notes_synthetiques: int


@router.get("/onboarding/jeux", response_model=list[JeuOnboardingOut])
def jeux_onboarding(
    utilisateur: dict = Depends(utilisateur_courant),
    db: Session = Depends(get_db),
):
    # Les notes déjà données par ce joueur : {game_id: note}
    mes_notes = {}
    for ligne in db.execute(
        text("SELECT game_id, rating FROM Users_Games WHERE user_id = :user AND rating IS NOT NULL"),
        {"user": utilisateur["id"]},
    ):
        mes_notes[ligne.game_id] = ligne.rating

    # Tous les jeux, avec leur nombre de notes (tous joueurs confondus), rangés en 3 groupes
    fixes = []
    deja_notes = []
    candidats = []
    poids = []
    for ligne in db.execute(
        text(
            "SELECT g.id, g.game_name, COUNT(ug.user_id) AS nb_notes FROM Games g "
            "LEFT JOIN Users_Games ug ON ug.game_id = g.id "
            "GROUP BY g.id, g.game_name ORDER BY g.id"
        )
    ):
        jeu = {"game_id": ligne.id, "game_name": ligne.game_name, "rating": mes_notes.get(ligne.id)}
        if ligne.game_name in JEUX_FIXES:
            jeu["groupe"] = "fixe"
            fixes.append(jeu)
        elif ligne.id in mes_notes:
            jeu["groupe"] = "deja_note"
            deja_notes.append(jeu)
        else:
            jeu["groupe"] = "aleatoire"
            candidats.append(jeu)
            # Moins un jeu a de notes, plus il a de chances d'être tiré (0 note : poids 1 ; 9 notes : poids 0,1)
            poids.append(1 / (1 + ligne.nb_notes))

    # Tirage sans remise : on tire un jeu selon les poids, on le retire des candidats, on recommence
    aleatoires = []
    while len(aleatoires) < NB_JEUX_ALEATOIRES and len(candidats) > 0:
        position = random.choices(range(len(candidats)), weights=poids)[0]
        aleatoires.append(candidats.pop(position))
        poids.pop(position)

    return fixes + deja_notes + aleatoires


@router.post("/notes", response_model=NotesOut, status_code=201)
def enregistrer_notes(
    donnees: EnvoiNotesIn,
    utilisateur: dict = Depends(utilisateur_courant),
    db: Session = Depends(get_db),
    modele: SvdModel | None = Depends(charger_modele),
):
    # On vérifie d'abord que tous les jeux existent, avant d'écrire quoi que ce soit
    for note in donnees.notes:
        jeu = db.execute(text("SELECT id FROM Games WHERE id = :id"), {"id": note.game_id}).fetchone()
        if jeu is None:
            raise HTTPException(status_code=404, detail="Jeu introuvable : " + str(note.game_id))

    # Une seule note par joueur et par jeu : on remplace l'ancienne s'il y en a une
    for note in donnees.notes:
        parametres = {
            "user": utilisateur["id"],
            "jeu": note.game_id,
            "note": note.rating,
            "source": donnees.source,
        }
        db.execute(
            text("DELETE FROM Users_Games WHERE user_id = :user AND game_id = :jeu"), parametres
        )
        # Pas de note (« Jamais joué ») : on s'arrête à la suppression
        if note.rating is not None:
            db.execute(
                text(
                    "INSERT INTO Users_Games (user_id, game_id, rating, source) "
                    "VALUES (:user, :jeu, :note, :source)"
                ),
                parametres,
            )
    db.commit()

    # Mise à jour immédiate du joueur dans le modèle en mémoire (fold-in), sans réentraîner :
    # ses recommandations tiennent compte de ses notes dès le prochain affichage
    if modele is not None:
        notes_du_joueur = []
        for ligne in db.execute(
            text("SELECT game_id, rating FROM Users_Games WHERE user_id = :user AND rating IS NOT NULL"),
            {"user": utilisateur["id"]},
        ):
            notes_du_joueur.append((ligne.game_id, ligne.rating))
        modele.mettre_a_jour_utilisateur(utilisateur["id"], notes_du_joueur)
    enregistrees = 0
    retirees = 0
    for note in donnees.notes:
        if note.rating is None:
            retirees += 1
        else:
            enregistrees += 1
    return {"notes_enregistrees": enregistrees, "notes_retirees": retirees}


@router.get("/admin/stats", response_model=StatsOut)
def statistiques(
    utilisateur: dict = Depends(utilisateur_courant),
    db: Session = Depends(get_db),
):
    # Réservé à l'admin : les autres comptes reçoivent 403 (connectés, mais pas autorisés)
    if utilisateur["role"] != "admin":
        raise HTTPException(status_code=403, detail="Réservé aux administrateurs")

    # Les utilisateurs synthétiques sont reconnus à leur nom (synth_...)
    reels = db.execute(text("SELECT COUNT(*) FROM Users WHERE user_name NOT LIKE 'synth%'")).scalar()
    synthetiques = db.execute(text("SELECT COUNT(*) FROM Users WHERE user_name LIKE 'synth%'")).scalar()
    notes_synth = db.execute(
        text(
            "SELECT COUNT(*) FROM Users_Games ug JOIN Users u ON u.id = ug.user_id "
            "WHERE u.user_name LIKE 'synth%'"
        )
    ).scalar()
    notes_onboarding = db.execute(
        text(
            "SELECT COUNT(*) FROM Users_Games ug JOIN Users u ON u.id = ug.user_id "
            "WHERE u.user_name NOT LIKE 'synth%' AND ug.source = 'onboarding'"
        )
    ).scalar()
    notes_interaction = db.execute(
        text(
            "SELECT COUNT(*) FROM Users_Games ug JOIN Users u ON u.id = ug.user_id "
            "WHERE u.user_name NOT LIKE 'synth%' AND ug.source = 'interaction'"
        )
    ).scalar()
    return {
        "utilisateurs_reels": reels,
        "utilisateurs_synthetiques": synthetiques,
        "notes_onboarding": notes_onboarding,
        "notes_interaction": notes_interaction,
        "notes_synthetiques": notes_synth,
    }
