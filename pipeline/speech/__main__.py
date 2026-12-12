"""python -m pipeline.speech < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.speech import run

run_module(run)
