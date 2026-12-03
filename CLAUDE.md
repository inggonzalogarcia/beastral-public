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
- **Lo que se ve en la URL lo arma Jekyll, no el archivo suelto.** Por eso `docs/` entero queda congelado: un PR
  sólo puede agregar los archivos de una `docs/terms/vN/` nueva y editar el índice. Nada bajo `docs/` empieza con
  `_` ni `.` (`_layouts/`, `_config.yml`, `.nojekyll`), ni una versión nueva ni el índice llevan front matter (un
  `permalink` pisaría la URL de otra versión), y ningún `.gitattributes` del repo cambia.
- **Una versión nueva trae los 6 idiomas** (`es`, `en`, `pt`, `de`, `fr`, `it`), ni uno más ni uno menos,
  en UTF-8 y sin archivos vacíos, y se agrega a la sección `## Versiones publicadas` del índice
  `docs/terms/README.md` (el texto `vN/`).
- **Un texto legal nuevo lo mergea el owner a mano.** Un PR que agrega archivos bajo `docs/terms/v*/` o que
  cambia el índice `docs/terms/README.md` nunca lo mergea la rutina (el merge guard de n8n-service lo niega con
  la marca de laptop): el merge del owner es la aprobación del texto. Un agente tampoco pone labels de aprobación.
- **Mergear a `main` publica.** Pages (modo *Deploy from a branch*) construye con el workflow
  `pages-build-deployment` de GitHub Actions: si Actions está caído, el merge queda en `main` pero la URL no se
  actualiza hasta que Actions vuelva.
- **Repo público:** nada de secretos ni datos de usuarios.

## La barra

```bash
python scripts/barra.py                    # tests del checker + el checker contra origin/main
python scripts/check_terms.py --base <ref> # solo el checker, contra otra base
```

Imprime `barra: N tests passed` y `terms: M archivos verificados ...`; sale distinto de 0 ante un rojo, un test
fallido, cero tests o una base ilegible (exit 2 del checker). Solo stdlib de Python 3.11.

La barra de la laptop (`run_target_bar.py`) corre **primero** el checker **de la base** (`HEAD^1` del merge-ref,
con `git` por ruta absoluta, sin `refs/replace` ni `.git/info/grafts`) y después la barra del PR. Eso aguanta un PR
que **reescribe su checker**: se lo juzga con el de `main`. **No** aguanta un PR que **ejecuta código hostil**: la
barra del PR corre como el usuario y puede tocar el clon, la config de git o lo que quiera, y eso alcanza a las
corridas siguientes (techo I-1, `jyotishastralchart#798`). Contra eso, la
laptop sólo mide PRs del owner y que no vengan de un fork, y un cambio fuera de `docs/terms/` lo integra el owner.
