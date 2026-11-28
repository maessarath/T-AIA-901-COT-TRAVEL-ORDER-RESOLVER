"""python -m pipeline.input < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.input import run

run_module(run)
