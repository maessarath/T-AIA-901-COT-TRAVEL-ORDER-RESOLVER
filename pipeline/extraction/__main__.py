"""python -m pipeline.extraction < req.json > out.json"""
import sys

from pipeline.cli import run_module
from pipeline.extraction import run

# Le cadrage impose l'UTF-8. Sous Windows, l'entrée et la sortie standard utilisent sinon
# l'encodage du système (cp1252) : « à » serait mal lu. À corriger aussi dans pipeline/cli.py.
sys.stdin.reconfigure(encoding="utf-8-sig")
sys.stdout.reconfigure(encoding="utf-8")
run_module(run)
