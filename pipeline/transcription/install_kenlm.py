"""Installe KenLM (lecture des modèles de langue) sous Python 3.13 et plus. À lancer une fois :

    python pipeline/transcription/install_kenlm.py

`pip install kenlm` échoue : le fichier C++ livré a été généré par un ancien Cython. On le régénère avant d'installer.
Il faut un compilateur C++ et les en-têtes de Python (`sudo apt install g++ python3-dev`).
"""
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
from pathlib import Path

VERSION = "0.3.0"


def pip(*args, cwd=None):
    subprocess.run([sys.executable, "-m", "pip", *args], check=True, cwd=cwd)


def main():
    try:
        import kenlm  # noqa: F401
        print("KenLM est déjà installé.")
        return
    except ImportError:
        pass
    if not shutil.which("g++"):
        sys.exit("Compilateur C++ absent. Lance d'abord : sudo apt install g++")
    if not (Path(sysconfig.get_paths()["include"]) / "Python.h").exists():
        version = f"{sys.version_info.major}.{sys.version_info.minor}"
        sys.exit(f"En-têtes de Python absents. Lance d'abord : sudo apt install python{version}-dev")
    print("Installation de KenLM : une à trois minutes…", flush=True)
    pip("install", "-q", "cython>=3", "setuptools", "wheel")
    with tempfile.TemporaryDirectory() as tmp:
        pip("download", "-q", f"kenlm=={VERSION}", "--no-deps", "--no-build-isolation", "--no-binary", "kenlm", "-d", tmp)
        with tarfile.open(Path(tmp) / f"kenlm-{VERSION}.tar.gz") as tar:
            tar.extractall(tmp, filter="data")
        source = Path(tmp) / f"kenlm-{VERSION}"
        subprocess.run([sys.executable, "-m", "cython", "--cplus", "-3", "python/kenlm.pyx", "-o", "python/kenlm.cpp"],
                       check=True, cwd=source)
        pip("install", "-q", "--no-build-isolation", ".", cwd=source)
    subprocess.run([sys.executable, "-c", "import kenlm; print('KenLM installé.')"], check=True)


if __name__ == "__main__":
    main()
