# CLAUDE.md — beastral-public

Repo **público** de BeAstral. Hoy aloja los Términos y Condiciones versionados (`docs/terms/vN/<idioma>.md`),
que GitHub Pages sirve desde `main` / `/docs` en `https://inggonzalogarcia.github.io/beastral-public/terms/vN/<idioma>`.
El bot y la web linkean ahí cuando piden aceptar los T&C (`TERMS_DOCS_BASE_URL`). Tickets: repo central
`inggonzalogarcia/jyotishastralchart`. El `repo-profile` del pipeline vive en `n8n-service`
(`.claude/repo-profiles/beastral-public.md`).

## Invariantes (rompé uno y el PR se rechaza)

- **Una versión publicada no cambia nunca.** Publicada = toda carpeta `docs/terms/vN/` que ya está en `main`.
  Modificar, borrar, renombrar o agregar un archivo dentro de ella es rojo: cada usuario aceptó un texto exacto
  y su URL tiene que seguir mostrando ese texto. Un cambio de redacción, por mínimo que sea, es una versión nueva.
- **Una versión nueva trae los 6 idiomas** (`es`, `en`, `pt`, `de`, `fr`, `it`), ni uno más ni uno menos,
  en UTF-8 y sin archivos vacíos, y se agrega al índice `docs/terms/README.md` (el texto `vN/`).
- **Mergear a `main` publica.** Pages (modo *Deploy from a branch*) construye con el workflow
  `pages-build-deployment` de GitHub Actions: si Actions está caído, el merge queda en `main` pero la URL no se
  actualiza hasta que Actions vuelva.
- **Repo público:** nada de secretos, datos de usuarios ni nombres de proveedores que el texto legal no declare.

## La barra

```bash
python scripts/barra.py                    # tests del checker + el checker contra origin/main
python scripts/check_terms.py --base <ref> # solo el checker, contra otra base
```

Imprime `barra: N tests passed` y `terms: M archivos verificados ...`; sale distinto de 0 ante un rojo, un test
fallido, cero tests o una base ilegible (exit 2 del checker). Solo stdlib de Python 3.11.

La barra de la laptop (`run_target_bar.py`) corre además el checker **de la base** (`HEAD^1` del merge-ref), no
el del PR: un PR que debilita `scripts/check_terms.py` no se juzga con su propia versión.
