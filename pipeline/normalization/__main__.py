"""python -m pipeline.normalization < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.normalization import run

run_module(run)
