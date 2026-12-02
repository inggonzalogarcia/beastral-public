#!/usr/bin/env python3
"""La barra del repo, en un comando: los tests del checker + el checker sobre el arbol.

    python scripts/barra.py [--base <ref>]

Imprime dos conteos en stdout, que la barra local de la laptop valida contra vacio:
    `barra: N tests passed`  y  `terms: M archivos verificados ...`
Sale distinto de 0 si un test falla, si no corrio ninguno, si el checker da rojo o ilegible, o si
no verifico ningun archivo (cero colectados nunca es verde). Solo stdlib.
"""
from __future__ import annotations

import argparse
import io
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

import check_terms  # noqa: E402


def correr_tests(directorio: Path = RAIZ / "tests") -> int:
    """Corre los tests de `directorio` y devuelve cuantos pasaron; -1 si alguno fallo o si no corrio ninguno."""
    tests = str(directorio)
    suite = unittest.defaultTestLoader.discover(tests, top_level_dir=tests)
    salida = io.StringIO()
    res = unittest.TextTestRunner(stream=salida, verbosity=1).run(suite)
    if not res.wasSuccessful() or res.testsRun == 0:
        sys.stdout.write(salida.getvalue())
        print(f"barra: ROJO, {res.testsRun} tests corridos, {len(res.failures)} fallas, {len(res.errors)} errores")
        return -1
    print(f"barra: {res.testsRun} tests passed")
    return res.testsRun


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="barra de beastral-public")
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--git", default="git")
    args = ap.parse_args(argv)
    pasaron = correr_tests()
    rc = check_terms.main(["--base", args.base, "--repo", str(RAIZ), "--git", args.git])
    if pasaron <= 0:
        return 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
