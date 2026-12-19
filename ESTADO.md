# ESTADO

## Lo completado

- Aplicación web **Rastro** terminada: layout de dos columnas 40/60, subida de foto con vista previa y arrastre, nombre/alias, acordeón "Más pistas" (correo, teléfono, ciudad/país), botón principal y progreso en vivo de 5 motores.
- Panel derecho con **Síntesis de Hallazgos** y lista de 8 tarjetas generadas según las pistas, ordenadas por relevancia, con avatar, plataforma, enlace directo, anillo de similitud facial e insignias verdes.
- Estados inicial, cargando (esqueletos), completado y error; reinicio completo de la búsqueda.
- Responsive para móviles con apilado de columnas, áreas seguras y ajustes a 900/640/420 px.
- Pruebas de interacción con jsdom superadas: flujo con nombre/correo/ciudad, flujo solo con foto, validaciones, orden por relevancia y reinicio.
- Workflow de GitHub Actions (`build.yml`) para validar, empaquetar el ZIP descargable y desplegar en GitHub Pages.
- Documentación del proyecto en `REPORTE_PROYECTO.md`.

## Archivos modificados

- `index.html` — creado.
- `css/styles.css` — creado.
- `js/app.js` — creado.
- `.github/workflows/build.yml` — creado.
- `REPORTE_PROYECTO.md` — creado.
- `ESTADO.md` — creado.

## Siguiente paso exacto

1. Configurar el remoto y publicar: `git remote add origin <URL_DEL_REPOSITORIO>` y `git push -u origin main`.
2. En GitHub, activar **Settings → Pages → Source: GitHub Actions**.
3. Ejecutar (o esperar) el workflow **Build y despliegue web** y abrir la URL de Pages; el ZIP `rastro-web` queda descargable en la pestaña **Actions**.
4. Opcional, solo si se requiere entrega Android: envolver la web con Capacitor y añadir un job de Gradle para APK/AAB (la entrega actual es una aplicación web).
