"""python -m pipeline.output < req.json > out.json  (l'affichage part sur stderr)"""
import sys

from pipeline.cli import run_module
from pipeline.output import run

run_module(lambda req: run(req, stream=sys.stderr))
