# Reporte del Proyecto · Rastro

Panel web de búsqueda OSINT (interfaz demostrativa) con carga de foto, pistas opcionales, progreso en vivo de cinco motores y síntesis de hallazgos.

---

## 1. Resumen de creación

El proyecto se construyó desde cero como una aplicación web estática, sin dependencias de ejecución, en el directorio `osint/`.

**Paso a paso:**

1. **Estructura y contenido.** Se creó `index.html` con la pantalla completa: cabecera de marca, título de sección, formulario de búsqueda, panel de progreso, bloque de síntesis y lista de resultados. Los iconos se dibujaron a mano como un sprite SVG inline (sin librerías ni fuentes de iconos externas).
2. **Sistema de diseño.** En `css/styles.css` se definieron tokens de color (`#F8FAFC` de fondo, tarjetas blancas, acento `#2563EB`, verde para coincidencias), radios, sombras suaves y tipografía del sistema. El layout principal usa `grid-template-columns: minmax(0, 2fr) minmax(0, 3fr)`, equivalente al 40 % / 60 % solicitado.
3. **Interacción.** En `js/app.js` se implementó la carga y previsualización de imagen (clic, arrastre y quitar), el acordeón accesible de "Más pistas", la validación del formulario y una simulación de rastreo con cinco motores, barras de progreso individuales y progreso total.
4. **Resultados.** Al terminar el rastreo se genera la síntesis de hallazgos (mejor coincidencia, número de fuentes y pistas usadas) y una lista de tarjetas ordenadas por relevancia, con avatar, plataforma, enlace, anillo de similitud e insignias verdes de las pistas que coincidieron.
5. **Responsive.** Por debajo de 900 px las dos columnas se apilan: primero el formulario y el progreso, después la síntesis y los resultados. A los 640 px se ajustan tipografía, paddings, avatares y campos. Se respetan las áreas seguras con `env(safe-area-inset-*)` y `viewport-fit=cover`.
6. **Verificación.** Se validó la sintaxis con `node --check` y se ejecutaron pruebas de interacción con `jsdom` sobre el HTML real: cinco motores inicializados, apertura del acordeón, validación vacía y de correo, rastreo completo al 100 %, ocho tarjetas ordenadas por relevancia, síntesis completada, insignias, flujo solo con foto y reinicio.

**Decisiones de diseño destacadas:**

- Estética SaaS minimalista y luminosa: fondo azulado muy claro, tarjetas blancas con bordes de 1 px, sombras amplias y suaves, y acento azul reservado para acciones y datos vivos.
- La similitud facial se muestra con un anillo cónico (`conic-gradient`) y las pistas coincidentes con insignias verdes, para separar visualmente "qué tan parecido" de "por qué coincide".
- Los estados están cubiertos: inicial, cargando (esqueletos con shimmer), completado y error.
- Todo el texto de usuario se escapa antes de insertarse en el DOM.

> **Alcance:** es un prototipo de interfaz. No hay backend, no se ejecuta reconocimiento facial real y los resultados son simulados. La foto permanece en el navegador mediante `URL.createObjectURL` y no se envía a ningún servidor.

---

## 2. Arquitectura y carpetas

```
osint/
├── index.html                    Pantalla principal y sprite de iconos SVG
├── css/
│   └── styles.css                Tokens, layout 40/60, componentes y responsive
├── js/
│   └── app.js                    Estado, carga de foto, progreso y render de resultados
├── .github/
│   └── workflows/
│       └── build.yml             Validación, empaquetado y despliegue en la nube
├── REPORTE_PROYECTO.md           Este documento
└── ESTADO.md                     Estado actual y siguiente paso
```

**Módulos:**

| Archivo | Responsabilidad |
| --- | --- |
| `index.html` | Semántica de la página, formulario, paneles, estados vacíos y sprite de iconos. |
| `css/styles.css` | Sistema visual completo: variables, cabecera, formulario, dropzone, inputs, acordeón, progreso, síntesis, tarjetas, esqueletos, animaciones y media queries. |
| `js/app.js` | Única fuente de estado de la UI: archivo seleccionado, motores, pistas, temporizadores, generación de resultados, reinicio y eventos. |
| `.github/workflows/build.yml` | En cada push a `main`: valida JS, empaqueta `rastro-web.zip`, lo sube como artefacto descargable y publica el sitio en GitHub Pages. |

---

## 3. Códigos y librerías utilizadas

- **HTML5** semántico y accesible (`aria-expanded`, `role="progressbar"`, regiones `aria-live`, `inert`).
- **CSS3** con Grid, Flexbox, custom properties, gradientes cónicos/radiales, animaciones y media queries.
- **JavaScript moderno (ES2020+)** en un IIFE, sin frameworks.
- **Node.js 20** solo para validación de sintaxis en el pipeline.
- **jsdom 31.3** únicamente como herramienta externa de prueba durante el desarrollo; no forma parte del proyecto entregado.

**Fragmentos clave:**

Relación 40/60 y adaptación a móvil:

```css
.workspace {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  gap: 24px;
}

@media (max-width: 900px) {
  .workspace { grid-template-columns: 1fr; }
}
```

Anillo de similitud facial:

```css
.score-ring {
  background: conic-gradient(var(--primary) calc(var(--score) * 1%), var(--border) 0);
}
```

Progreso en vivo por motor (extracto):

```js
const elapsed = Math.min(1, (performance.now() - startedAt) / duration);
const eased = 1 - Math.pow(1 - elapsed, 2.4);
engine.progress = Math.round(eased * 100);
engine.bar.style.width = `${engine.progress}%`;
updateOverall();
if (elapsed >= 1) { /* marcar Listo y comprobar el total */ }
```

**Pantalla y orientación:** al ser una aplicación web de utilidad, se mantiene en orientación vertical natural, sin pantalla completa inmersiva y sin ocultar barras del sistema. Se respetan las áreas seguras para que el contenido no invada la barra de estado ni la navegación.

**Entrega en la nube:** al tratarse de una web estática y no de una app Android nativa, el pipeline publica el sitio y un ZIP descargable (`rastro-web`) en lugar de APK/AAB. Si en el futuro se necesita distribución Android, el siguiente paso sería envolverla con Capacitor y añadir el job de Gradle correspondiente.

---

## 4. Guía de uso y compilación

**Ejecutar en local (no requiere build):**

```bash
cd osint
python3 -m http.server 8080
```

Abrir `http://localhost:8080`.

**Uso:**

1. Arrastra una foto o haz clic en la zona de carga.
2. Escribe un nombre o alias.
3. Abre "Más pistas" si tienes correo, teléfono o ciudad/país.
4. Pulsa **Iniciar Búsqueda** y observa el progreso de los cinco motores.
5. Revisa la **Síntesis de Hallazgos** y las tarjetas ordenadas por relevancia.
6. Usa **Nueva búsqueda** para limpiar todo y empezar de nuevo.

**Compilación / publicación:**

- El repositorio ya está preparado para GitHub Actions.
- Al hacer push a `main`, el workflow **Build y despliegue web** valida el JavaScript, publica en GitHub Pages y deja el artefacto `rastro-web.zip` descargable desde la pestaña **Actions**.
- Para activarlo: subir el repositorio a GitHub y configurar **Settings → Pages → Source: GitHub Actions**.

**Repositorio de GitHub:** pendiente de configurar el remoto. El proyecto está versionado en Git local y listo para publicarse (ver `ESTADO.md`).

---

*Interfaz demostrativa de OSINT. Los resultados son simulados y no representan personas reales.*
