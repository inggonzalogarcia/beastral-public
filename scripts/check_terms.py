#!/usr/bin/env python3
"""Barra de los T&C publicos: una version PUBLICADA no cambia nunca (jyotishastralchart#1817).

    python scripts/check_terms.py [--base <ref>] [--head <ref>] [--git <ruta a git>]

Compara el arbol de `--head` (default `HEAD`) contra el de `--base` (default `origin/main`), los
dos como COMMITS de git: lo que no esta commiteado no se mide. Solo stdlib.

Pages sirve `docs/` RENDERIZADO por Jekyll, no los archivos sueltos: un layout, un `_config.yml`,
un `.nojekyll` o un `permalink` en el front matter de otro archivo cambian lo que se ve en la URL de
una version publicada sin tocar su blob (SEC H-1 de #1817). Por eso se congela `docs/` ENTERO.

Reglas (cada violacion es una linea `ROJO: ...`):
  1. `docs/` es identico a la base (mismas rutas, mismo blob, mismo modo), salvo dos cosas:
     el indice `docs/terms/README.md` puede cambiar, y se pueden AGREGAR los archivos
     `docs/terms/vN/<idioma>.md` de una version NUEVA. Publicada = toda `docs/terms/vN/` de la
     base: modificar, borrar, renombrar o agregarle un archivo es ROJO. Las rutas se comparan
     tambien sin distinguir mayusculas (`docs/Terms/v4/es.md` es una ruta nueva, no una version).
  2. Nada bajo `docs/` con un componente que empiece con `_` o `.` (`_layouts/`, `_config.yml`,
     `.nojekyll`): Jekyll los lee como configuracion.
  3. Una version nueva trae EXACTAMENTE los 6 idiomas: es, en, pt, de, fr, it.
  4. El indice lista cada version con el texto `vN/` DENTRO de su seccion `## Versiones publicadas`.
  5. Todo archivo de una version es UTF-8 valido y no esta vacio (ni solo espacios).
  6. Ni una version nueva ni el indice llevan front matter (`---` al principio): con front matter
     Jekyll acepta un `permalink` que pisa la URL de una version publicada.
  7. Todo archivo bajo `docs/` es un archivo comun (modo 100644): ni symlink ni submodulo.
  8. Todo `.gitattributes` del repo (en cualquier ruta) es identico al de la base, o falta en los
     dos: un `working-tree-encoding` cambia los bytes que se publican sin cambiar el blob.

Fail-closed: una base o un head que git no resuelve, una base SIN versiones publicadas (una base
equivocada haria pasar cualquier reescritura) o un error al leer un blob salen con exit 2.

Exit: 0 verde (imprime `terms: N archivos verificados ...`) · 1 rojo · 2 ilegible.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys

DOCS = "docs/"
TERMS = "docs/terms"
INDICE = f"{TERMS}/README.md"
SECCION_INDICE = "## Versiones publicadas"
IDIOMAS = frozenset({"es", "en", "pt", "de", "fr", "it"})
MODO_ARCHIVO = "100644"
_VERSION = re.compile(r"^v[1-9][0-9]*$")
_ARCHIVO_DE_VERSION = re.compile(r"^docs/terms/(v[1-9][0-9]*)/(es|en|pt|de|fr|it)\.md$")
_FRONT_MATTER = re.compile(r"^﻿?\s*---")

VERDE, ROJO, ILEGIBLE = 0, 1, 2
GIT = "git"


class Ilegible(Exception):
    """Algo que git no pudo contestar: la barra no mide y sale 2."""


def _git(repo: str, *args: str) -> bytes:
    try:
        r = subprocess.run([GIT, "-C", repo, *args], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Ilegible(f"git {' '.join(args)}: {exc}") from None
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace").strip()
        raise Ilegible(f"git {' '.join(args)}: exit {r.returncode}: {err}")
    return r.stdout


def _commit(repo: str, ref: str) -> str:
    return _git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").decode().strip()


def arbol(repo: str, commit: str) -> dict[str, tuple[str, str]]:
    """`{ruta: (modo, objeto)}` de TODO el arbol de ese commit."""
    out = _git(repo, "ls-tree", "-r", "-z", "--full-tree", commit)
    entradas = {}
    for item in filter(None, out.split(b"\0")):
        meta, _, ruta = item.partition(b"\t")
        modo, _tipo, objeto = meta.decode().split(" ")
        entradas[ruta.decode("utf-8", "surrogateescape")] = (modo, objeto)
    return entradas


def _de_docs(entradas: dict) -> dict:
    """Lo que Pages podria leer: toda ruta que empieza con `docs/`, sin distinguir mayusculas."""
    return {r: e for r, e in entradas.items() if r.lower().startswith(DOCS)}


def versiones(entradas: dict) -> set[str]:
    """Los `vN` de los archivos `docs/terms/vN/<idioma>.md` (ruta exacta, en minusculas)."""
    return {m.group(1) for r in entradas if (m := _ARCHIVO_DE_VERSION.match(r))}


def _publicada_de(ruta: str) -> str | None:
    partes = ruta.split("/")
    if len(partes) >= 4 and "/".join(partes[:2]) == TERMS and _VERSION.match(partes[2]):
        return partes[2]
    return None


def _docs_congelado(base: dict, head: dict, publicadas: set[str]) -> list[str]:
    """Regla 1: `docs/` igual a la base, salvo el indice y los archivos de una version nueva."""
    rojos = []
    for ruta in sorted(base):
        if ruta == INDICE:
            continue
        v = _publicada_de(ruta)
        if ruta not in head:
            que = f"version publicada {v}, el archivo se borro o se renombro" if v else "se borro o se renombro"
            rojos.append(f"ROJO: {ruta}: {que}")
        elif head[ruta] != base[ruta]:
            que = f"version publicada {v}, el archivo cambio" if v else "cambio (docs/ no cambia fuera de una version nueva)"
            rojos.append(f"ROJO: {ruta}: {que}")
    base_min = {r.lower() for r in base}
    for ruta in sorted(set(head) - set(base)):
        m = _ARCHIVO_DE_VERSION.match(ruta)
        v = _publicada_de(ruta)
        if ruta.lower() in base_min:
            rojos.append(f"ROJO: {ruta}: choca sin distinguir mayusculas con una ruta de la base")
        elif v in publicadas:
            rojos.append(f"ROJO: {ruta}: version publicada {v}, no se le agregan archivos")
        elif not m:
            rojos.append(f"ROJO: {ruta}: en docs/ solo se agregan docs/terms/vN/<idioma>.md de una version nueva")
    return rojos


def _ocultos(head: dict) -> list[str]:
    """Regla 2: nada bajo `docs/` que empiece con `_` o `.` (configuracion de Jekyll)."""
    return [f"ROJO: {ruta}: bajo docs/ nada empieza con '_' ni '.' (Jekyll lo lee como configuracion)"
            for ruta in sorted(head) if any(p[:1] in ("_", ".") for p in ruta.split("/")[1:])]


def _modos(head: dict) -> list[str]:
    """Regla 7: todo archivo de `docs/` es un archivo comun."""
    return [f"ROJO: {ruta}: modo {modo}, tiene que ser un archivo comun ({MODO_ARCHIVO})"
            for ruta, (modo, _) in sorted(head.items()) if modo != MODO_ARCHIVO]


def _nuevas(head: dict, nuevas: set[str]) -> list[str]:
    """Regla 3: una version nueva trae exactamente los 6 idiomas."""
    rojos = []
    for v in sorted(nuevas, key=lambda x: int(x[1:])):
        nombres = {m.group(2) for r in head if (m := _ARCHIVO_DE_VERSION.match(r)) and m.group(1) == v}
        faltan = sorted(IDIOMAS - nombres)
        if faltan:
            rojos.append(f"ROJO: version nueva {v}: faltan {', '.join(i + '.md' for i in faltan)}")
    return rojos


def _texto(repo: str, objeto: str) -> str | None:
    try:
        return _git(repo, "cat-file", "blob", objeto).decode("utf-8")
    except UnicodeDecodeError:
        return None


def _contenido(repo: str, head: dict, publicadas: set[str]) -> list[str]:
    """Reglas 5 y 6: UTF-8, no vacio y, si es nuevo, sin front matter."""
    rojos = []
    for ruta, (_, objeto) in sorted(head.items()):
        m = _ARCHIVO_DE_VERSION.match(ruta)
        if not m:
            continue
        texto = _texto(repo, objeto)
        if texto is None:
            rojos.append(f"ROJO: {ruta}: no es UTF-8 valido")
        elif not texto.strip():
            rojos.append(f"ROJO: {ruta}: esta vacio")
        elif m.group(1) not in publicadas and _FRONT_MATTER.match(texto):
            rojos.append(f"ROJO: {ruta}: lleva front matter ('---' al principio)")
    return rojos


def _seccion_indice(texto: str) -> str | None:
    """El cuerpo de `## Versiones publicadas`, hasta el proximo encabezado de nivel 1 o 2."""
    lineas = texto.splitlines()
    for i, linea in enumerate(lineas):
        if linea.strip() == SECCION_INDICE:
            cuerpo = []
            for otra in lineas[i + 1:]:
                if re.match(r"^#{1,2}\s", otra):
                    break
                cuerpo.append(otra)
            return "\n".join(cuerpo)
    return None


def _indice(repo: str, head: dict, todas: set[str]) -> list[str]:
    """Reglas 4 y 6 sobre el indice."""
    if INDICE not in head:
        return [f"ROJO: falta el indice {INDICE}"]
    texto = _texto(repo, head[INDICE][1])
    if texto is None:
        return [f"ROJO: {INDICE}: no es UTF-8 valido"]
    if _FRONT_MATTER.match(texto):
        return [f"ROJO: {INDICE}: lleva front matter ('---' al principio)"]
    seccion = _seccion_indice(texto)
    if seccion is None:
        return [f"ROJO: {INDICE}: falta la seccion `{SECCION_INDICE}`"]
    return [f"ROJO: {INDICE}: `{SECCION_INDICE}` no lista la version {v} (falta el texto `{v}/`)"
            for v in sorted(todas, key=lambda x: int(x[1:]))
            if not re.search(rf"(?<!\w){re.escape(v)}/", seccion)]


def _gitattributes(base: dict, head: dict) -> list[str]:
    """Regla 8: todo `.gitattributes` igual al de la base (o ausente en los dos)."""
    rutas = {r for r in set(base) | set(head) if r.rsplit("/", 1)[-1].lower() == ".gitattributes"}
    return [f"ROJO: {ruta}: un .gitattributes no cambia (cambia los bytes publicados sin cambiar el blob)"
            for ruta in sorted(rutas) if base.get(ruta) != head.get(ruta)]


def verificar(repo: str, base_ref: str, head_ref: str) -> tuple[list[str], dict]:
    """(violaciones, resumen). Levanta `Ilegible` si git no contesta o la base no tiene versiones."""
    base_sha, head_sha = _commit(repo, base_ref), _commit(repo, head_ref)
    base_todo, head_todo = arbol(repo, base_sha), arbol(repo, head_sha)
    base, head = _de_docs(base_todo), _de_docs(head_todo)
    publicadas = versiones(base)
    if not publicadas:
        raise Ilegible(f"la base {base_ref} ({base_sha[:7]}) no tiene ninguna {TERMS}/vN/: "
                       "no hay contra que medir (fail-closed)")
    nuevas = versiones(head) - publicadas
    rojos = (_docs_congelado(base, head, publicadas) + _ocultos(head) + _modos(head)
             + _nuevas(head, nuevas) + _contenido(repo, head, publicadas)
             + _indice(repo, head, versiones(head) | publicadas) + _gitattributes(base_todo, head_todo))
    archivos = sum(1 for r in head if _ARCHIVO_DE_VERSION.match(r))
    return rojos, {"base": base_sha, "head": head_sha, "archivos": archivos,
                   "publicadas": len(publicadas), "nuevas": sorted(nuevas)}


def main(argv: list[str] | None = None) -> int:
    global GIT
    ap = argparse.ArgumentParser(description="barra de los T&C publicos")
    ap.add_argument("--base", default="origin/main", help="commit contra el que se mide (default origin/main)")
    ap.add_argument("--head", default="HEAD", help="commit que se mide (default HEAD)")
    ap.add_argument("--repo", default=".", help="raiz del clon (default .)")
    ap.add_argument("--git", default="git", help="ruta ABSOLUTA a git (la barra de la laptop no lo busca en el cwd)")
    args = ap.parse_args(argv)
    GIT = args.git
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
