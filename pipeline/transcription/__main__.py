"""python -m pipeline.transcription < req.json > out.json"""
from pipeline.cli import run_module
from pipeline.transcription import run

run_module(run)
