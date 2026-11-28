"""python -m pipeline.translation --step 4|11 < req.json > out.json"""
import argparse

from pipeline.cli import run_module
from pipeline.translation import to_english, to_user_language

parser = argparse.ArgumentParser(prog="python -m pipeline.translation")
parser.add_argument("--step", type=int, choices=(4, 11), default=4)
run_module(to_english if parser.parse_args().step == 4 else to_user_language)
