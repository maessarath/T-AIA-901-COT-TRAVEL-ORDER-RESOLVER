"""python -m pipeline.extraction < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.extraction import run

run_module(run)
