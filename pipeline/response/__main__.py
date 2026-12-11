"""python -m pipeline.response < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.response import run

run_module(run)
