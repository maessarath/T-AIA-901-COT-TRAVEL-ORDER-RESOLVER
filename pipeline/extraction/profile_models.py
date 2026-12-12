"""Coût de chaque modèle sur le CPU : temps de chargement, latence par phrase (médiane, p95) et mémoire.

    python -m pipeline.extraction.profile_models --backends rules spacy transformer transformer_int8

Chaque modèle est mesuré dans un processus neuf, pour que la mémoire de l'un ne fausse pas l'autre.
Mémoire : mémoire de travail du processus après chargement (Windows : WorkingSet ; Linux : VmRSS).
Résultat : docs/extraction/results/profile.json.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "docs" / "extraction" / "results"


def rss_mb() -> float:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                               "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                               "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        kernel32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE  # sinon le handle 64 bits est tronqué
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
        return pmc.WorkingSetSize / 2 ** 20
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith("VmRSS"):
                return int(line.split()[1]) / 1024
    return float("nan")


def measure(backend: str, n: int) -> dict:
    """Mesure un seul modèle (appelé dans un processus neuf)."""
    from pipeline.extraction.dataset import read_jsonl
    from pipeline.extraction.module import load_extractor

    texts = [r["text"] for r in read_jsonl(ROOT / "data" / "extraction" / "test_generated.jsonl")][:n]
    base = rss_mb()
    t0 = time.perf_counter()
    ext = load_extractor(backend)
    load_s = time.perf_counter() - t0
    ext.extract(texts[0])  # premier appel (initialisations paresseuses)
    lat = []
    for t in texts:
        t1 = time.perf_counter()
        ext.extract(t)
        lat.append(1000 * (time.perf_counter() - t1))
    lat.sort()
    return {"backend": backend, "load_seconds": round(load_s, 2), "ms_median": round(statistics.median(lat), 2),
            "ms_p95": round(lat[int(0.95 * (len(lat) - 1))], 2), "memory_mb": round(rss_mb() - base, 0), "n": len(lat)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--backends", nargs="+", default=["rules"])
    parser.add_argument("--n", type=int, default=150)
    parser.add_argument("--one", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.one:
        print(json.dumps(measure(args.one, args.n)))
        return
    rows = []
    for backend in args.backends:
        out = subprocess.run([sys.executable, "-m", "pipeline.extraction.profile_models", "--one", backend, "--n", str(args.n)],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONWARNINGS": "ignore"})
        line = [l for l in out.stdout.splitlines() if l.startswith("{")]
        if not line:
            print(f"{backend} : échec\n{out.stderr[-800:]}")
            continue
        rows.append(json.loads(line[-1]))
        r = rows[-1]
        print(f"| {backend} | {r['load_seconds']} s | {r['ms_median']} ms | {r['ms_p95']} ms | {r['memory_mb']:.0f} Mo |", flush=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "profile.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
