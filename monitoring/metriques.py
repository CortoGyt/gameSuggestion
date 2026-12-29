"""Métriques Prometheus propres au modèle, exposées sur /metrics avec celles du processus de l'API."""

from prometheus_client import Counter, Histogram

# Temps mis par le modèle (Ollama) pour écrire une explication, en secondes
DUREE_EXPLICATION = Histogram(
    "explication_duree_secondes",
    "Temps de génération d'une explication par le modèle (Ollama)",
    buckets=[1, 2, 5, 10, 20, 30, 60, 120],
)

# Nombre d'explications impossibles (modèle injoignable : réponse 503)
EXPLICATIONS_EN_ECHEC = Counter(
    "explication_echecs_total",
    "Explications impossibles car le modèle ne répond pas (réponse 503)",
)

# Nombre de listes de recommandations servies, selon leur origine : svd ou preferences
RECOMMANDATIONS_PAR_SOURCE = Counter(
    "recommandations_total",
    "Listes de recommandations servies, selon leur origine (svd ou preferences)",
    ["source"],
)
