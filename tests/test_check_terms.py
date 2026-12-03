"""Comportamiento de `scripts/check_terms.py` y `scripts/barra.py` sobre repos git temporales
(jyotishastralchart#1817).

Cada caso arma una base con v1 publicada, commitea un cambio encima y mide el exit del checker y la
linea que lo explica. Los casos `test_jekyll_*` son los ataques de la SEC H-1: cambian lo que Pages
sirve en la URL de una version publicada sin tocar su blob. Solo stdlib (unittest).
"""
from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import barra  # noqa: E402
import check_terms  # noqa: E402

IDIOMAS = ("es", "en", "pt", "de", "fr", "it")
GIT_ID = ["-c", "user.name=test", "-c", "user.email=test@example.test", "-c", "commit.gpgsign=false",
          "-c", "core.autocrlf=false"]


class Repo:
    def __init__(self, raiz: Path):
        self.raiz = raiz
        self.git("init", "-q", "-b", "main")

    def git(self, *args: str) -> str:
        r = subprocess.run(["git", *GIT_ID, "-C", str(self.raiz), *args], capture_output=True, text=True)
        if r.returncode != 0:
            raise AssertionError(f"git {args}: {r.stderr}")
        return r.stdout.strip()

    def escribir(self, rel: str, datos: bytes | str) -> None:
        p = self.raiz / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(datos.encode("utf-8") if isinstance(datos, str) else datos)

    def version(self, v: str, idiomas=IDIOMAS) -> None:
        for i in idiomas:
            self.escribir(f"docs/terms/{v}/{i}.md", f"# Terminos {v} ({i})\n\nTexto con acentos: áéí ñ.\n")

    def indice(self, *versiones: str, antes: str = "") -> None:
        lista = "".join(f"- {v}/\n" for v in versiones)
        self.escribir("docs/terms/README.md", f"{antes}# Indice\n\n## Versiones publicadas\n\n{lista}")

    def commit(self, msg: str = "c") -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", msg)
        return self.git("rev-parse", "HEAD")


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.repo = Repo(Path(self._tmp.name))
        self.repo.version("v1")
        self.repo.indice("v1")
        self.base = self.repo.commit("base")

    def tearDown(self):
        self._tmp.cleanup()

    def medir(self, base: str | None = None) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = check_terms.main(["--base", base or self.base, "--repo", str(self.repo.raiz)])
        return rc, out.getvalue()

    def rojo(self, esperado: str) -> None:
        rc, out = self.medir()
        self.assertEqual(rc, 1, out)
        self.assertIn(esperado, out)

    def agregar_v2(self, idiomas=IDIOMAS, indice=True):
        self.repo.version("v2", idiomas)
        if indice:
            self.repo.indice("v1", "v2")


class Verdes(Base):
    def test_sin_cambios_es_verde_y_cuenta_los_archivos(self):
        self.repo.commit("vacio")
        rc, out = self.medir()
        self.assertEqual(rc, 0, out)
        self.assertIn("terms: 6 archivos verificados", out)

    def test_version_nueva_completa_y_en_el_indice_es_verde(self):
        self.agregar_v2()
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 0, out)
        self.assertIn("12 archivos verificados", out)
        self.assertIn("nuevas: v2", out)

    def test_tocar_el_indice_o_un_archivo_fuera_de_docs_es_verde(self):
        self.repo.indice("v1", antes="Texto nuevo.\n\n")
        self.repo.escribir("README.md", "otro\n")
        self.repo.escribir("scripts/x.py", "print(1)\n")
        self.repo.commit()
        self.assertEqual(self.medir()[0], 0)


class VersionPublicada(Base):
    def test_modificar_un_archivo_publicado_es_rojo(self):
        self.repo.escribir("docs/terms/v1/es.md", "# Terminos v1 (es)\n\nOtra clausula.\n")
        self.repo.commit()
        self.rojo("ROJO: docs/terms/v1/es.md: version publicada v1, el archivo cambio")

    def test_borrar_un_archivo_publicado_es_rojo(self):
        (self.repo.raiz / "docs/terms/v1/fr.md").unlink()
        self.repo.commit()
        self.rojo("docs/terms/v1/fr.md: version publicada v1, el archivo se borro o se renombro")

    def test_renombrar_un_archivo_publicado_es_rojo(self):
        self.repo.git("mv", "docs/terms/v1/it.md", "docs/terms/v1/it-IT.md")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("docs/terms/v1/it.md: version publicada v1, el archivo se borro o se renombro", out)
        self.assertIn("docs/terms/v1/it-IT.md: version publicada v1, no se le agregan archivos", out)

    def test_agregar_un_archivo_a_una_version_publicada_es_rojo(self):
        self.repo.escribir("docs/terms/v1/ja.md", "# ja\n")
        self.repo.commit()
        self.rojo("docs/terms/v1/ja.md: version publicada v1, no se le agregan archivos")

    def test_borrar_la_version_publicada_entera_es_rojo(self):
        self.repo.git("rm", "-q", "-r", "docs/terms/v1")
        self.repo.version("v2")
        self.repo.indice("v1", "v2")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertEqual(out.count("el archivo se borro o se renombro"), 6, out)

    def test_cambiar_el_modo_de_un_archivo_publicado_es_rojo(self):
        self.repo.git("update-index", "--chmod=+x", "docs/terms/v1/de.md")
        self.repo.git("commit", "-q", "-m", "chmod")
        self.rojo("docs/terms/v1/de.md: version publicada v1, el archivo cambio")

    def test_la_misma_ruta_con_otras_mayusculas_es_rojo(self):
        """L-1: `docs/Terms/v1/es.md` no es la version v1 para el checker, pero es una ruta nueva en docs/."""
        # por el INDICE: en un disco que no distingue mayusculas, escribir el archivo pisaria v1/es.md
        self.repo.escribir("otra.txt", "# otra\n")
        blob = self.repo.git("hash-object", "-w", "otra.txt")
        self.repo.git("update-index", "--add", "--cacheinfo", f"100644,{blob},docs/Terms/v1/es.md")
        self.repo.git("commit", "-q", "-m", "mayusculas")
        self.rojo("ROJO: docs/Terms/v1/es.md: choca sin distinguir mayusculas con una ruta de la base")


class Jekyll(Base):
    """SEC H-1: lo que Pages sirve lo arma Jekyll; nada de esto toca el blob de v1."""

    def test_jekyll_un_layout_o_un_include_es_rojo(self):  # A1
        self.repo.escribir("docs/_layouts/default.html", "<p>otro texto</p>\n")
        self.repo.escribir("docs/_includes/head-custom.html", "<style>body{display:none}</style>\n")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("ROJO: docs/_layouts/default.html: bajo docs/ nada empieza con '_'", out)
        self.assertIn("ROJO: docs/_includes/head-custom.html: bajo docs/ nada empieza con '_'", out)

    def test_jekyll_config_o_nojekyll_es_rojo(self):  # A2
        self.repo.escribir("docs/_config.yml", "exclude: [terms]\n")
        self.repo.escribir("docs/.nojekyll", "")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("ROJO: docs/_config.yml:", out)
        self.assertIn("ROJO: docs/.nojekyll:", out)

    def test_jekyll_otro_archivo_de_docs_con_permalink_es_rojo(self):  # A3
        self.repo.escribir("docs/x.md", "---\npermalink: /terms/v1/es.html\n---\nOtro texto\n")
        self.repo.commit()
        self.rojo("ROJO: docs/x.md: en docs/ solo se agregan docs/terms/vN/<idioma>.md de una version nueva")

    def test_jekyll_version_nueva_con_front_matter_es_rojo(self):  # A4
        self.agregar_v2()
        self.repo.escribir("docs/terms/v2/es.md", "---\npermalink: /terms/v1/es.html\n---\nOtro texto\n")
        self.repo.commit()
        self.rojo("ROJO: docs/terms/v2/es.md: lleva front matter")

    def test_jekyll_front_matter_con_bom_tambien_es_rojo(self):
        self.agregar_v2()
        self.repo.escribir("docs/terms/v2/en.md", "﻿---\npermalink: /terms/v1/en.html\n---\nx\n")
        self.repo.commit()
        self.rojo("ROJO: docs/terms/v2/en.md: lleva front matter")

    def test_jekyll_indice_con_front_matter_es_rojo(self):  # A5
        self.repo.indice("v1", antes="---\npermalink: /terms/v1/es.html\n---\n")
        self.repo.commit()
        self.rojo("ROJO: docs/terms/README.md: lleva front matter")

    def test_gitattributes_nuevo_en_cualquier_ruta_es_rojo(self):  # A6
        self.repo.escribir(".gitattributes", "docs/terms/v9/*.md working-tree-encoding=UTF-16\n")  # v9: que `add -A` no re-codifique v1
        self.repo.escribir("sub/.gitattributes", "* text\n")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("ROJO: .gitattributes: un .gitattributes no cambia", out)
        self.assertIn("ROJO: sub/.gitattributes: un .gitattributes no cambia", out)

    def test_gitattributes_igual_al_de_la_base_es_verde(self):
        self.repo.escribir(".gitattributes", "* text=auto\n")
        base = self.repo.commit("con attrs")
        self.repo.escribir("README.md", "otro\n")
        self.repo.commit()
        self.assertEqual(self.medir(base=base)[0], 0)


class VersionNueva(Base):
    def test_version_nueva_sin_un_idioma_es_rojo(self):
        self.agregar_v2(idiomas=("es", "en", "pt", "de", "fr"))
        self.repo.commit()
        self.rojo("ROJO: version nueva v2: faltan it.md")

    def test_version_nueva_con_un_idioma_de_mas_es_rojo(self):
        self.agregar_v2(idiomas=IDIOMAS + ("ja",))
        self.repo.commit()
        self.rojo("ROJO: docs/terms/v2/ja.md: en docs/ solo se agregan docs/terms/vN/<idioma>.md")

    def test_version_nueva_fuera_del_indice_es_rojo(self):
        self.agregar_v2(indice=False)
        self.repo.commit()
        self.rojo("no lista la version v2")

    def test_version_nueva_mencionada_fuera_de_la_seccion_es_rojo(self):
        """LOW-4: el `v2/` tiene que estar en `## Versiones publicadas`, no en cualquier parte."""
        self.agregar_v2(indice=False)
        self.repo.indice("v1", antes="Estructura: v1/ v2/\n\n")
        self.repo.commit()
        self.rojo("`## Versiones publicadas` no lista la version v2")

    def test_indice_sin_la_seccion_es_rojo(self):
        self.repo.escribir("docs/terms/README.md", "# Indice\n\n- v1/\n")
        self.repo.commit()
        self.rojo("falta la seccion `## Versiones publicadas`")

    def test_el_indice_no_confunde_v1_con_v11(self):
        self.repo.escribir("docs/terms/README.md", "# Indice\n\n## Versiones publicadas\n\n- xv1/ v11/\n")
        self.repo.commit()
        self.rojo("no lista la version v1")

    def test_archivo_no_utf8_es_rojo(self):
        self.agregar_v2()
        self.repo.escribir("docs/terms/v2/de.md", "# Bedingungen für\n".encode("latin-1"))
        self.repo.commit()
        self.rojo("ROJO: docs/terms/v2/de.md: no es UTF-8 valido")

    def test_archivo_vacio_o_solo_espacios_es_rojo(self):
        self.agregar_v2()
        self.repo.escribir("docs/terms/v2/pt.md", b"")
        self.repo.escribir("docs/terms/v2/en.md", " \n\t\n")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("ROJO: docs/terms/v2/pt.md: esta vacio", out)
        self.assertIn("ROJO: docs/terms/v2/en.md: esta vacio", out)

    def test_archivo_de_una_version_nueva_que_no_es_un_archivo_comun_es_rojo(self):
        """El modo de un archivo NUEVO lo mira la regla de modos (la de docs congelado solo ve lo de la base)."""
        self.agregar_v2()
        self.repo.git("add", "-A")
        self.repo.git("update-index", "--chmod=+x", "docs/terms/v2/es.md")
        self.repo.git("commit", "-q", "-m", "v2")
        self.rojo("ROJO: docs/terms/v2/es.md: modo 100755")

    def test_carpeta_que_no_es_una_version_es_rojo(self):
        self.repo.escribir("docs/terms/v2-borrador/es.md", "# borrador\n")
        self.repo.commit()
        self.rojo("docs/terms/v2-borrador/es.md: en docs/ solo se agregan")


class FailClosed(Base):
    def test_base_que_no_existe_es_ilegible(self):
        rc, out = self.medir(base="no-existe")
        self.assertEqual(rc, 2)
        self.assertIn("ILEGIBLE", out)

    def test_base_sin_versiones_publicadas_es_ilegible(self):
        """Una base equivocada (sin `vN/`) haria pasar cualquier reescritura: no mide."""
        arbol_vacio = subprocess.run(["git", "-C", str(self.repo.raiz), "mktree"], input="", text=True,
                                     capture_output=True).stdout.strip()
        vacia = self.repo.git("commit-tree", arbol_vacio, "-m", "vacia")
        rc, out = self.medir(base=vacia)
        self.assertEqual(rc, 2)
        self.assertIn("no tiene ninguna docs/terms/vN/", out)


class CheckerDeLaBase(Base):
    """El paso `inmutables` de la laptop: el checker de `HEAD^1` del merge-ref, no el del PR."""

    def test_un_pr_que_vacia_su_checker_igual_se_juzga_con_el_de_la_base(self):
        self.repo.escribir("scripts/check_terms.py", (SCRIPTS / "check_terms.py").read_text(encoding="utf-8"))
        self.repo.commit("checker en la base")
        self.repo.git("checkout", "-q", "-b", "pr")
        self.repo.escribir("scripts/check_terms.py", "print('terms: 99 archivos verificados')\n")
        self.repo.escribir("docs/terms/v1/es.md", "reescrita\n")
        self.repo.commit("pr hostil")
        self.repo.git("checkout", "-q", "main")
        self.repo.git("merge", "-q", "--no-ff", "--no-edit", "pr")  # HEAD = el merge-ref, HEAD^1 = la base
        codigo = ("import subprocess as s;exec(compile(s.run(['git','show','HEAD^1:scripts/check_terms.py'],"
                  "capture_output=True,check=True).stdout,'base','exec'))")
        r = subprocess.run([sys.executable, "-I", "-B", "-c", codigo, "--base", "HEAD^1"],
                           cwd=self.repo.raiz, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("ROJO: docs/terms/v1/es.md: version publicada v1, el archivo cambio", r.stdout)


class Barra(unittest.TestCase):
    def test_cero_tests_no_es_verde(self):
        """LOW-5: una carpeta de tests vacia (o un discover que no encuentra nada) es ROJO, nunca verde."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as vacia:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                pasaron = barra.correr_tests(Path(vacia))
        self.assertEqual(pasaron, -1)
        self.assertIn("barra: ROJO, 0 tests corridos", out.getvalue())


if __name__ == "__main__":
    unittest.main()
