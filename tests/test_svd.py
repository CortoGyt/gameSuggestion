from ml.svd.model import SvdModel
from ml.svd.train import rmse, rmse_base

# 3 utilisateurs, 4 jeux : u1 et u2 aiment les jeux 1-2, u3 aime les jeux 3-4
NOTES = [
    (1, 1, 5), (1, 2, 5), (1, 3, 1),
    (2, 1, 4), (2, 2, 5), (2, 4, 2),
    (3, 3, 5), (3, 4, 5), (3, 1, 1),
]


def test_les_notes_predites_restent_entre_1_et_5():
    modele = SvdModel(nb_facteurs=2).fit(NOTES)
    for user_id in [1, 2, 3]:
        for game_id in [1, 2, 3, 4]:
            assert 1.0 <= modele.predict(user_id, game_id) <= 5.0


def test_on_ne_recommande_pas_un_jeu_deja_note():
    modele = SvdModel(nb_facteurs=2).fit(NOTES)
    recommandes = modele.recommend(1, n=10)
    ids = []
    for game_id, _note in recommandes:
        ids.append(game_id)
    assert ids == [4]


# Deux groupes de joueurs aux goûts opposés :
# les joueurs 1 à 3 aiment les jeux 1 à 3 et pas les jeux 4 à 6 ; les joueurs 4 à 6, l'inverse.
# Pour chaque joueur, une note est mise de côté (TEST) : le modèle ne la voit pas pendant l'entraînement.
ENTRAINEMENT = [
    (1, 1, 5), (1, 2, 5), (1, 4, 1), (1, 5, 1), (1, 6, 1),
    (2, 1, 5), (2, 3, 4), (2, 4, 1), (2, 5, 2), (2, 6, 1),
    (3, 2, 4), (3, 3, 5), (3, 4, 2), (3, 5, 1), (3, 6, 1),
    (4, 1, 1), (4, 2, 1), (4, 3, 1), (4, 4, 5), (4, 5, 5),
    (5, 1, 2), (5, 2, 1), (5, 3, 1), (5, 5, 4), (5, 6, 5),
    (6, 1, 1), (6, 2, 2), (6, 4, 4), (6, 5, 5), (6, 6, 5),
]
TEST = [(1, 3, 5), (2, 2, 5), (3, 1, 5), (4, 6, 5), (5, 4, 5), (6, 3, 1)]


def test_le_svd_predit_mieux_que_la_moyenne_du_joueur():
    # Même règle que l'entraînement réel : un modèle n'est utile que s'il bat la moyenne du joueur
    modele = SvdModel(nb_facteurs=2).fit(ENTRAINEMENT)
    assert rmse(modele, TEST) < rmse_base(ENTRAINEMENT, TEST)
