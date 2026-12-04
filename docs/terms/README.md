# Términos y Condiciones — BeAstral

Documentos legales versionados, servidos por **GitHub Pages** desde este folder. El bot Telegram [@BeAstralBot](https://t.me/BeAstralBot) linkea a estas URLs cuando solicita aceptación al usuario.

## Estructura

```
docs/terms/
  v1/  v2/  v3/  v4/  v5/   ← una carpeta por versión, cada una con el mismo set de idiomas
    es.md  en.md  pt.md  it.md  fr.md  de.md
```

## Convención de versionado

- Versión vigente: definida por la env var `TERMS_VERSION` del backend (webapp-api del stack privado).
- Versión publicada más reciente: **v5** (2026-12-01): cláusulas de edad mínima y menores, y los proveedores de inteligencia artificial nombrados.
- Cuando se bumpea (v1 → v2), se crea `v2/` con los 6 documentos y se actualiza la env var. A partir de ese momento, todos los usuarios con `terms_version != v2` reciben el T&C nuevo al próximo interactuar (gate automático).
- **Los folders viejos NO se borran** — quedan accesibles por path inmutable, permitiendo al usuario consultar exactamente la versión que aceptó.

## URLs públicas (GitHub Pages)

Una vez habilitado Pages (Settings → Pages → Source: `main` branch, folder `/docs`), los documentos quedan disponibles en:

```
https://inggonzalogarcia.github.io/beastral-public/terms/v1/es
https://inggonzalogarcia.github.io/beastral-public/terms/v1/en
https://inggonzalogarcia.github.io/beastral-public/terms/v1/pt
https://inggonzalogarcia.github.io/beastral-public/terms/v1/it
https://inggonzalogarcia.github.io/beastral-public/terms/v1/fr
https://inggonzalogarcia.github.io/beastral-public/terms/v1/de
```

> Para habilitar: GitHub repo → Settings → Pages → Build and deployment → Source: "Deploy from a branch" → Branch: `main` / `/docs` → Save.

## Trazabilidad legal

Cada aceptación queda registrada en el backend con `terms_version` + `terms_accepted_at`. Combinado con que los documentos viven en commits inmutables de este repo público, hay prueba completa de qué versión exacta aceptó cada usuario y cuándo.

## Versiones publicadas

Una versión publicada **no cambia nunca**: la barra del repo (`python scripts/barra.py`) da rojo si un PR modifica, borra o renombra un archivo de una `vN/` que ya está en `main`. Una versión nueva trae los 6 idiomas y se agrega a esta lista.

- v1/ — [es](v1/es.md) · [en](v1/en.md) · [pt](v1/pt.md) · [it](v1/it.md) · [fr](v1/fr.md) · [de](v1/de.md)
- v2/ — [es](v2/es.md) · [en](v2/en.md) · [pt](v2/pt.md) · [it](v2/it.md) · [fr](v2/fr.md) · [de](v2/de.md)
- v3/ — [es](v3/es.md) · [en](v3/en.md) · [pt](v3/pt.md) · [it](v3/it.md) · [fr](v3/fr.md) · [de](v3/de.md)
- v4/ — [es](v4/es.md) · [en](v4/en.md) · [pt](v4/pt.md) · [it](v4/it.md) · [fr](v4/fr.md) · [de](v4/de.md)
- v5/ — [es](v5/es.md) · [en](v5/en.md) · [pt](v5/pt.md) · [it](v5/it.md) · [fr](v5/fr.md) · [de](v5/de.md)
