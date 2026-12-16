# Cambios

Todos los cambios importantes de CORREOS//MAPA. Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/); versiones según [SemVer](https://semver.org/lang/es/).

## [Sin publicar]

### Añadido
- Pruebas automáticas en GitHub Actions (Windows y Linux, Python 3.9 y 3.13) con insignia en el README.
- README en inglés (la versión en español pasa a `README.es.md`).
- Análisis de seguridad con CodeQL y avisos de Dependabot para las dependencias.
- GIF de demostración en el README (`assets/demo.gif`, con datos de prueba).

## [1.0.0] - 2026-12-13

### Añadido
- Organizador local de correos y de las cuentas asociadas a cada uno (una cuenta puede ir con varios correos).
- Búsqueda única que ignora mayúsculas y tildes, acepta palabras parciales y tolera erratas leves.
- Filtros por categoría y correo, archivado, copias de seguridad, exportar/importar `.json`.
- Servidor solo en `127.0.0.1` con token por arranque, comprobación de `Host`/`Origin` y CSP estricta.
- Sin campos para contraseñas ni códigos, a propósito.

[Sin publicar]: https://github.com/3spC0d3x/Correos/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/3spC0d3x/Correos/releases/tag/v1.0.0
