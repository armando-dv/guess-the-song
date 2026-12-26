# Adivina la canción (prototipo)

Juego de fiesta para móvil: suena una canción y el grupo compite por acertar artista, título y año.
Un jugador hace de anfitrión y mira la pantalla; los demás escuchan.
Hay dos modos: «Todos a la vez» y «Por turnos», en el que en cada ronda adivina una sola persona.

Es una web estática sin dependencias de construcción: `index.html` contiene todo el juego.

- El reproductor es siempre YouTube (oficial). Con `?sim` en la dirección se usa uno simulado, solo para pruebas.
- La versión se muestra abajo a la derecha (constante `VERSION` en index.html).
- Idiomas: español e inglés. Todos los textos están en el objeto `I18N` de index.html; con `?lang=es` o `?lang=en` en la dirección se fuerza el idioma.
- Las canciones salen de `songs.json`, que genera el flujo de GitHub Actions "Catálogo de canciones" (ver `catalog/README.md`).
  Si no existe o no carga (por ejemplo, al abrir el archivo directamente), se usan 18 canciones de ejemplo sin verificar.
- En la pantalla de partida se filtra por década, género e idioma; con menos de 30 canciones no se puede empezar.
- No guardar claves ni datos personales en este repositorio: es público.
