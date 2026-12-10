"""Paramètres de l'étape 5 · Est-ce un trajet ?

Rien n'est codé en dur dans le module : changer de classifieur ou de seuil se fait ici.
"""
from __future__ import annotations

# Classifieur actif. Valeurs prévues : "keywords" (factice), puis "tfidf", "spacy", "transformer".
BACKEND = "keywords"

# Seuil de décision sur la probabilité « trajet » (utilisé par les classifieurs probabilistes).
THRESHOLD = 0.5

# Emplacement des modèles entraînés (dossier exclu de Git, voir .gitignore).
MODEL_DIR = "models/intent"
