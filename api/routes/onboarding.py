"""Onboarding des nouveaux utilisateurs : quelques jeux connus à noter, puis l'enregistrement des notes.
Les notes servent au SVD au prochain entraînement (python -m ml.svd.train).
Route réservée à l'admin : statistiques des notes.
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from api.database import get_db
from api.security import utilisateur_courant

router = APIRouter()

# Jeux proposés à la notation, écrits par nom : les id changent à chaque reset_games, pas les noms.
# Choisis pour couvrir bas / moyen / haut sur chaque axe et des styles variés.
JEUX_ONBOARDING = [
    "Super Mario World",
    "Celeste",
    "The Legend of Zelda: Ocarina of Time",
    "Dark Souls",
    "Pokémon Red",
    "Undertale",
    "Doom",
    "Minecraft",
    "Slay the Spire",
    "Pac-Man",
    "Mario Kart 8 Deluxe",
    "Super Smash Bros. Melee",
]


class JeuOnboardingOut(BaseModel):
    game_id: int
    game_name: str
    rating: int | None = None  # note déjà donnée par le joueur ; None s'il ne l'a pas noté


class UneNoteIn(BaseModel):
    game_id: int
    rating: int = Field(ge=1, le=5)


class EnvoiNotesIn(BaseModel):
    source: Literal["onboarding", "interaction"]
    notes: list[UneNoteIn] = Field(max_length=50)


class NotesOut(BaseModel):
    notes_enregistrees: int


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
    # LEFT JOIN : on garde tous les jeux de la liste, avec la note du joueur s'il en a donné une
    requete = text(
        "SELECT g.id, g.game_name, ug.rating FROM Games g "
        "LEFT JOIN Users_Games ug ON ug.game_id = g.id AND ug.user_id = :user "
        "WHERE g.game_name IN :noms ORDER BY g.id"
    ).bindparams(bindparam("noms", expanding=True))
    resultat = []
    for ligne in db.execute(requete, {"noms": JEUX_ONBOARDING, "user": utilisateur["id"]}):
        resultat.append({"game_id": ligne.id, "game_name": ligne.game_name, "rating": ligne.rating})
    return resultat


@router.post("/notes", response_model=NotesOut, status_code=201)
def enregistrer_notes(
    donnees: EnvoiNotesIn,
    utilisateur: dict = Depends(utilisateur_courant),
    db: Session = Depends(get_db),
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
        db.execute(
            text(
                "INSERT INTO Users_Games (user_id, game_id, rating, source) "
                "VALUES (:user, :jeu, :note, :source)"
            ),
            parametres,
        )
    db.commit()
    return {"notes_enregistrees": len(donnees.notes)}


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
