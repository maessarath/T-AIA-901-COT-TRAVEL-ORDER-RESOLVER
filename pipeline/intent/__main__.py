"""python -m pipeline.intent < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.intent import run

run_module(run)
