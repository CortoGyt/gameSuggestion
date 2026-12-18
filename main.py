import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app

from api.routes import (
    auth,
    explanations,
    games,
    health,
    onboarding,
    preferences,
    recommendations,
)
from config.settings import get_settings

settings = get_settings()

app = FastAPI(
    title="Game Suggestion API",
    description="Système de recommandation de jeux de speedrun (SVD + RAG)",
    version="0.1.0",
)

# Origines autorisées explicitement (plus de "*" avec credentials)
origins = []
for origin in settings.CORS_ORIGINS.split(","):
    origin = origin.strip()
    if origin:
        origins.append(origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(games.router, prefix="/api/v1", tags=["jeux"])
app.include_router(auth.router, prefix="/api/v1", tags=["authentification"])
app.include_router(preferences.router, prefix="/api/v1", tags=["préférences"])
app.include_router(explanations.router, prefix="/api/v1", tags=["explications"])
app.include_router(recommendations.router, prefix="/api/v1", tags=["recommandations"])
app.include_router(onboarding.router, prefix="/api/v1", tags=["onboarding et notes"])

# Métriques Prometheus (modèle et processus de l'API), lues par Prometheus sur /metrics
app.mount("/metrics", make_asgi_app())

if __name__ == "__main__":
    uvicorn.run(app, host=settings.API_HOST, port=settings.API_PORT)
