# Adivina la canción (prototipo)

Juego de fiesta para móvil: suena una canción y el grupo compite por acertar artista, título y año.
Un jugador hace de anfitrión y mira la pantalla; los demás escuchan.

Es una web estática sin dependencias de construcción: `index.html` contiene todo el juego.

- El reproductor es siempre YouTube (oficial). Con `?sim` en la dirección se usa uno simulado, solo para pruebas.
- La versión se muestra abajo a la derecha (constante `VERSION` en index.html).
- Idiomas: español e inglés. Todos los textos están en el objeto `I18N` de index.html; con `?lang=es` o `?lang=en` en la dirección se fuerza el idioma.
- Las canciones, los años y los vídeos son de ejemplo y no están verificados.
- No guardar claves ni datos personales en este repositorio: es público.
