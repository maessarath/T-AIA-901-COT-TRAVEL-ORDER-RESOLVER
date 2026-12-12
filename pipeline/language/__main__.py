"""python -m pipeline.language < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.language import run

run_module(run)
