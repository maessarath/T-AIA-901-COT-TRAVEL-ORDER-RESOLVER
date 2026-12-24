"""Paramètres de l'étape 5 · Est-ce un trajet ?

Rien n'est codé en dur dans le module : changer de classifieur, de modèle ou de seuil se fait ici.
"""
from __future__ import annotations

# Classifieur actif : "transformer" (DistilBERT fine-tuné) ou "keywords" (repérage de mots-clés).
BACKEND = "transformer"

# Modèle publié sur Hugging Face Hub (public) et version figée (étiquette du dépôt).
# Changer de version ne se fait qu'ici : tout le pipeline utilise alors le nouveau modèle.
MODEL_REPO = "R8th/travel-intent-distilbert"
MODEL_REVISION = "v1"

# Copie locale facultative du modèle (dossier exclu de Git). S'il contient un config.json,
# il est utilisé à la place du Hub : utile pour une démonstration sans réseau.
MODEL_DIR = "models/intent"

# Longueur maximale en tokens : la même valeur qu'à l'entraînement.
MAX_LENGTH = 64

# Seuil de décision sur la probabilité « trip ». 0,5 équivaut à prendre la classe la plus probable.
THRESHOLD = 0.5
