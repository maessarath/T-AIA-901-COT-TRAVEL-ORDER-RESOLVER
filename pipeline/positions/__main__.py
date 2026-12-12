"""python -m pipeline.positions < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.positions import run

run_module(run)
