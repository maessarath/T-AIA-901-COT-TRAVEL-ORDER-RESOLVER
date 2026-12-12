"""python -m pipeline.routing < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.routing import run

run_module(run)
