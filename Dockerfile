# Une seule image pour l'API (uvicorn) et le front (streamlit) : seule la commande de départ change
FROM python:3.12-slim

WORKDIR /app

# Les dépendances d'abord : Docker garde cette étape en cache tant que requirements.txt ne change pas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Puis le code (le modèle SVD, l'index ChromaDB et les secrets n'y sont pas : voir .dockerignore)
COPY . .

# Commande par défaut : l'API ; le service front la remplace par streamlit dans docker-compose.yml
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
