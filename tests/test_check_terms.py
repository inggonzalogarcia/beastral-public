"""Comportamiento de `scripts/check_terms.py` sobre repos git temporales (jyotishastralchart#1817).

Cada caso arma una base con v1 publicada, commitea un cambio encima y mide el exit del checker
y la linea que lo explica. Solo stdlib (unittest).
"""
from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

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

    def commit(self, msg: str = "c") -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", msg)
        return self.git("rev-parse", "HEAD")


class CheckTerms(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.repo = Repo(Path(self._tmp.name))
        self.repo.version("v1")
        self.repo.escribir("docs/terms/README.md", "# Indice\n\n- v1/\n")
        self.base = self.repo.commit("base")

    def tearDown(self):
        self._tmp.cleanup()

    def medir(self, base: str | None = None) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = check_terms.main(["--base", base or self.base, "--repo", str(self.repo.raiz)])
        return rc, out.getvalue()

    def agregar_v2(self, idiomas=IDIOMAS, indice=True):
        self.repo.version("v2", idiomas)
        if indice:
            self.repo.escribir("docs/terms/README.md", "# Indice\n\n- v1/\n- v2/\n")

    # -- verdes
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

    def test_tocar_el_indice_o_un_archivo_fuera_de_terms_es_verde(self):
        self.repo.escribir("docs/terms/README.md", "# Indice nuevo\n\nVersiones: v1/\n")
        self.repo.escribir("README.md", "otro\n")
        self.repo.commit()
        self.assertEqual(self.medir()[0], 0)

    # -- rojos: version publicada
    def test_modificar_un_archivo_publicado_es_rojo(self):
        self.repo.escribir("docs/terms/v1/es.md", "# Terminos v1 (es)\n\nOtra clausula.\n")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("ROJO: docs/terms/v1/es.md: version publicada v1, el archivo cambio", out)

    def test_borrar_un_archivo_publicado_es_rojo(self):
        (self.repo.raiz / "docs/terms/v1/fr.md").unlink()
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("docs/terms/v1/fr.md: version publicada v1, el archivo se borro o se renombro", out)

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
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("docs/terms/v1/ja.md: version publicada v1, no se le agregan archivos", out)

    def test_borrar_la_version_publicada_entera_es_rojo(self):
        self.repo.git("rm", "-q", "-r", "docs/terms/v1")
        self.repo.version("v2")
        self.repo.escribir("docs/terms/README.md", "# Indice\n\n- v1/\n- v2/\n")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertEqual(out.count("el archivo se borro o se renombro"), 6, out)

    def test_cambiar_el_modo_de_un_archivo_publicado_es_rojo(self):
        self.repo.git("update-index", "--chmod=+x", "docs/terms/v1/de.md")
        self.repo.git("commit", "-q", "-m", "chmod")
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("docs/terms/v1/de.md: version publicada v1, el archivo cambio", out)

    # -- rojos: version nueva
    def test_version_nueva_sin_un_idioma_es_rojo(self):
        self.agregar_v2(idiomas=("es", "en", "pt", "de", "fr"))
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("ROJO: version nueva v2: faltan it.md", out)

    def test_version_nueva_con_un_idioma_de_mas_es_rojo(self):
        self.agregar_v2(idiomas=IDIOMAS + ("ja",))
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("ROJO: version nueva v2: sobran ja.md", out)

    def test_version_nueva_fuera_del_indice_es_rojo(self):
        self.agregar_v2(indice=False)
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("no lista la version v2", out)

    def test_el_indice_no_confunde_v1_con_v11(self):
        self.repo.escribir("docs/terms/README.md", "# Indice\n\n- xv1/ v11/\n")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("no lista la version v1", out)

    def test_archivo_no_utf8_es_rojo(self):
        self.agregar_v2()
        self.repo.escribir("docs/terms/v2/de.md", "# Bedingungen für\n".encode("latin-1"))
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("ROJO: docs/terms/v2/de.md: no es UTF-8 valido", out)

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
        """El modo de un archivo NUEVO lo mira la regla de forma (la de inmutables solo ve lo publicado)."""
        self.agregar_v2()
        self.repo.git("add", "-A")
        self.repo.git("update-index", "--chmod=+x", "docs/terms/v2/es.md")
        self.repo.git("commit", "-q", "-m", "v2")
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("ROJO: docs/terms/v2/es.md: modo 100755", out)

    def test_carpeta_que_no_es_una_version_es_rojo(self):
        self.repo.escribir("docs/terms/v2-borrador/es.md", "# borrador\n")
        self.repo.commit()
        rc, out = self.medir()
        self.assertEqual(rc, 1)
        self.assertIn("docs/terms/v2-borrador/es.md: bajo docs/terms/ solo van", out)

    # -- fail-closed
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


if __name__ == "__main__":
    unittest.main()
