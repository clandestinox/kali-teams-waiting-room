# Teams Waiting Room

> Respaldo técnico del proyecto, generado el 2026-12-06.

Sala de espera para reuniones: backend de aplicación, frontend SPA servido por Nginx y PostgreSQL. Permite gestionar el acceso de participantes antes de ingresar a la videollamada.

![Stack](https://img.shields.io/badge/stack-fastapi%20%7C%20uvicorn%20%7C%20SQLAlchemy%20%7C%20asyncpg%20%7C%20pydantic-blue)

## Contenido

- [Arquitectura](#arquitectura)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Requisitos](#requisitos)
- [Despliegue](#despliegue)
- [Variables de entorno](#variables-de-entorno)
- [Operación](#operación)
- [Seguridad y datos excluidos](#seguridad-y-datos-excluidos)

## Arquitectura

| Servicio | Imagen / Build | Puertos | Depende de |
|---|---|---|---|
| `db` | `postgres:16-alpine` | — | — |
| `app` | `build: ./backend` | — | db |
| `nginx` | `nginx:1.27-alpine` | 8090:80 | app |

**Características principales**

- Backend de gestión de salas de espera
- Frontend SPA con Nginx
- PostgreSQL 16
- Red y volúmenes gestionados por Compose

## Estructura del proyecto

```text
├── backend/  (3 archivos)
├── frontend/  (7 archivos)
├── README.md
├── docker-compose.yml
├── nginx.conf
```

## Requisitos

- Docker Engine 24 o superior
- Docker Compose v2 (`docker compose`)
- Acceso a las imágenes y registros utilizados por los servicios

## Despliegue

```bash
# 1. Preparar variables de entorno
# revisar y crear .env si el compose lo requiere

# 2. Levantar el stack
docker compose up -d

# 3. Verificar estado y logs
docker compose ps
docker compose logs -f --tail=100
```

## Variables de entorno

El proyecto no incluye un archivo `.env.example`. Revisar el compose para detectar variables requeridas.

## Operación

```bash
docker compose restart <servicio>   # reiniciar un servicio
docker compose pull && docker compose up -d   # actualizar imágenes
docker compose down                # detener el stack (conserva volúmenes)
```

## Seguridad y datos excluidos

Este repositorio fue preparado como respaldo de código y configuración. Se excluyeron deliberadamente:

- Bases de datos, dumps SQL, archivos SQLite y volúmenes de datos (`volumes/`, `db_data/`, `pgdata/`, etc.).
- Archivos `.env` reales, certificados, claves privadas y material criptográfico.
- Credenciales y secretos embebidos en archivos de configuración; los valores fueron reemplazados por `CHANGE_ME`.
- Directorios de runtime (`data/`, `uploads/`, `logs/`, `storage/`, `node_modules/`, artefactos de build).

Antes de desplegar, completar las variables en `.env` con las credenciales del entorno y rotar cualquier secreto que haya estado expuesto.

## Origen

- **Host:** `10.250.10.21`
- **Ruta original:** `/home/djeldres/ia/teams-waiting-room`
- **Fecha de respaldo:** 2026-12-06

---
_Respaldo técnico de proyecto interno. Todos los derechos reservados._
