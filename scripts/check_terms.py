#!/usr/bin/env python3
"""Barra de los T&C publicos: una version PUBLICADA no cambia nunca (jyotishastralchart#1817).

    python scripts/check_terms.py [--base <ref>] [--head <ref>]

Compara el arbol de `--head` (default `HEAD`) contra el de `--base` (default `origin/main`), los
dos como COMMITS de git: lo que no esta commiteado no se mide. Solo stdlib.

Reglas (cada violacion es una linea `ROJO: ...`):
  1. Publicada = toda carpeta `docs/terms/vN/` que existe en la base. Sus archivos tienen que
     estar en head con el MISMO blob y el mismo modo: modificar, borrar, renombrar o agregar
     un archivo dentro de una version publicada es ROJO.
  2. Una version nueva (`vN/` en head y no en la base) trae EXACTAMENTE los 6 idiomas:
     es, en, pt, de, fr, it (`<idioma>.md`), ni uno mas ni uno menos.
  3. El indice `docs/terms/README.md` lista cada version de head (el texto `vN/`).
  4. Todo archivo de una version es UTF-8 valido y no esta vacio (ni solo espacios).
  5. Bajo `docs/terms/` solo hay `README.md` y `vN/<idioma>.md`, como archivos comunes
     (modo 100644): un symlink, un submodulo o una carpeta con otro nombre es ROJO.

Fail-closed: una base o un head que git no resuelve, una base SIN versiones publicadas (una base
equivocada haria pasar cualquier reescritura) o un error al leer un blob salen con exit 2.

Exit: 0 verde (imprime `terms: N archivos verificados ...`) · 1 rojo · 2 ilegible.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys

TERMS = "docs/terms"
INDICE = f"{TERMS}/README.md"
IDIOMAS = frozenset({"es", "en", "pt", "de", "fr", "it"})
MODO_ARCHIVO = "100644"
_VERSION = re.compile(r"^v[1-9][0-9]*$")

VERDE, ROJO, ILEGIBLE = 0, 1, 2


class Ilegible(Exception):
    """Algo que git no pudo contestar: la barra no mide y sale 2."""


def _git(repo: str, *args: str) -> bytes:
    try:
        r = subprocess.run(["git", "-C", repo, *args], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Ilegible(f"git {' '.join(args)}: {exc}") from None
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace").strip()
        raise Ilegible(f"git {' '.join(args)}: exit {r.returncode}: {err}")
    return r.stdout


def _commit(repo: str, ref: str) -> str:
    return _git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").decode().strip()


def arbol(repo: str, commit: str) -> dict[str, tuple[str, str]]:
    """`{ruta: (modo, blob)}` de todo lo que hay bajo `docs/terms/` en ese commit."""
    out = _git(repo, "ls-tree", "-r", "-z", "--full-tree", commit, "--", TERMS)
    entradas = {}
    for item in filter(None, out.split(b"\0")):
        meta, _, ruta = item.partition(b"\t")
        modo, _tipo, blob = meta.decode().split(" ")
        entradas[ruta.decode("utf-8", "surrogateescape")] = (modo, blob)
    return entradas


def versiones(entradas: dict[str, tuple[str, str]]) -> set[str]:
    """Los nombres `vN` de las carpetas de version (las rutas `docs/terms/vN/...`)."""
    out = set()
    for ruta in entradas:
        partes = ruta.split("/")
        if len(partes) >= 4 and _VERSION.match(partes[2]):
            out.add(partes[2])
    return out


def _forma(entradas: dict[str, tuple[str, str]]) -> list[str]:
    """Regla 5: solo `README.md` y `vN/<idioma>.md`, como archivos comunes."""
    rojos = []
    for ruta, (modo, _) in sorted(entradas.items()):
        partes = ruta.split("/")
        if ruta == INDICE:
            ok_ruta = True
        else:
            ok_ruta = len(partes) == 4 and bool(_VERSION.match(partes[2])) and partes[3].endswith(".md")
        if not ok_ruta:
            rojos.append(f"ROJO: {ruta}: bajo {TERMS}/ solo van README.md y vN/<idioma>.md")
        elif modo != MODO_ARCHIVO:
            rojos.append(f"ROJO: {ruta}: modo {modo}, tiene que ser un archivo comun ({MODO_ARCHIVO})")
    return rojos


def _inmutables(base: dict, head: dict, publicadas: set[str]) -> list[str]:
    """Regla 1: cada archivo de una version publicada sigue identico, y no aparecen archivos nuevos."""
    rojos = []
    for v in sorted(publicadas):
        prefijo = f"{TERMS}/{v}/"
        en_base = {r: e for r, e in base.items() if r.startswith(prefijo)}
        en_head = {r: e for r, e in head.items() if r.startswith(prefijo)}
        for ruta in sorted(en_base):
            if ruta not in en_head:
                rojos.append(f"ROJO: {ruta}: version publicada {v}, el archivo se borro o se renombro")
            elif en_head[ruta] != en_base[ruta]:
                rojos.append(f"ROJO: {ruta}: version publicada {v}, el archivo cambio")
        for ruta in sorted(set(en_head) - set(en_base)):
            rojos.append(f"ROJO: {ruta}: version publicada {v}, no se le agregan archivos")
    return rojos


def _nuevas(head: dict, nuevas: set[str]) -> list[str]:
    """Regla 2: una version nueva trae exactamente los 6 idiomas."""
    rojos = []
    for v in sorted(nuevas):
        prefijo = f"{TERMS}/{v}/"
        nombres = {r[len(prefijo):] for r in head if r.startswith(prefijo)}
        esperados = {f"{i}.md" for i in IDIOMAS}
        faltan, sobran = sorted(esperados - nombres), sorted(nombres - esperados)
        if faltan:
            rojos.append(f"ROJO: version nueva {v}: faltan {', '.join(faltan)}")
        if sobran:
            rojos.append(f"ROJO: version nueva {v}: sobran {', '.join(sobran)} (solo {', '.join(sorted(IDIOMAS))})")
    return rojos


def _contenido(repo: str, head: dict) -> list[str]:
    """Regla 4: cada archivo de una version es UTF-8 valido y no esta vacio."""
    rojos = []
    for ruta, (_, blob) in sorted(head.items()):
        if ruta == INDICE:
            continue
        datos = _git(repo, "cat-file", "blob", blob)
        try:
            texto = datos.decode("utf-8")
        except UnicodeDecodeError as exc:
            rojos.append(f"ROJO: {ruta}: no es UTF-8 valido (byte {exc.start})")
            continue
        if not texto.strip():
            rojos.append(f"ROJO: {ruta}: esta vacio")
    return rojos


def _indice(repo: str, head: dict, todas: set[str]) -> list[str]:
    """Regla 3: el README lista cada version (el texto `vN/`, no precedido por una letra o digito)."""
    if INDICE not in head:
        return [f"ROJO: falta el indice {INDICE}"]
    datos = _git(repo, "cat-file", "blob", head[INDICE][1])
    try:
        texto = datos.decode("utf-8")
    except UnicodeDecodeError:
        return [f"ROJO: {INDICE}: no es UTF-8 valido"]
    return [f"ROJO: {INDICE}: no lista la version {v} (falta el texto `{v}/`)"
            for v in sorted(todas, key=lambda x: int(x[1:]))
            if not re.search(rf"(?<!\w){re.escape(v)}/", texto)]


def verificar(repo: str, base_ref: str, head_ref: str) -> tuple[list[str], dict]:
    """(violaciones, resumen). Levanta `Ilegible` si git no contesta o la base no tiene versiones."""
    base_sha, head_sha = _commit(repo, base_ref), _commit(repo, head_ref)
    base, head = arbol(repo, base_sha), arbol(repo, head_sha)
    publicadas = versiones(base)
    if not publicadas:
        raise Ilegible(f"la base {base_ref} ({base_sha[:7]}) no tiene ninguna {TERMS}/vN/: "
                       "no hay contra que medir (fail-closed)")
    todas = versiones(head) | publicadas
    nuevas = versiones(head) - publicadas
    rojos = (_forma(head) + _inmutables(base, head, publicadas) + _nuevas(head, nuevas)
             + _contenido(repo, head) + _indice(repo, head, todas))
    archivos = sum(1 for r in head if r != INDICE)
    return rojos, {"base": base_sha, "head": head_sha, "archivos": archivos,
                   "publicadas": len(publicadas), "nuevas": sorted(nuevas)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="origin/main", help="commit contra el que se mide (default origin/main)")
    ap.add_argument("--head", default="HEAD", help="commit que se mide (default HEAD)")
    ap.add_argument("--repo", default=".", help="raiz del clon (default .)")
    args = ap.parse_args(argv)
    try:
        rojos, res = verificar(args.repo, args.base, args.head)
    except Ilegible as exc:
        print(f"ILEGIBLE: {exc}")
        return ILEGIBLE
    for linea in rojos:
        print(linea)
    if rojos:
        print(f"terms: ROJO, {len(rojos)} violacion(es) contra {args.base} ({res['base'][:7]})")
        return ROJO
    nuevas = ", ".join(res["nuevas"]) or "ninguna"
    print(f"terms: {res['archivos']} archivos verificados contra {args.base} ({res['base'][:7]}); "
          f"{res['publicadas']} versiones publicadas intactas; nuevas: {nuevas}")
    return VERDE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
