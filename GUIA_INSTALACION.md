# Guía de Instalación y Uso — Sistema de Horarios UNFV (EPIS)

Esta guía detalla paso a paso cómo descargar, instalar y ejecutar el **Sistema de Horarios y Matrícula UNFV (EPIS)** en cualquier computadora usando **Git** y **Docker**, desde la descarga del repositorio en GitHub hasta la verificación en el navegador.

---

## 1. Requisitos Previos

Antes de comenzar, asegúrate de tener instalado lo siguiente:

1. **Git:** [Descargar Git](https://git-scm.com/downloads)
2. **Docker Desktop** (incluye Docker y Docker Compose): [Descargar Docker Desktop](https://www.docker.com/products/docker-desktop/)
   - En Windows/Mac, abre **Docker Desktop** y espera a que aparezca el estado **"Engine running"** antes de ejecutar los comandos.

> **Nota:** No es necesario instalar Python, Node.js ni PostgreSQL localmente; todo se ejecuta dentro de los contenedores de Docker.

---

## 2. Descarga del Proyecto desde GitHub

Abre una terminal (**PowerShell** en Windows, o Terminal en Mac/Linux) en la carpeta donde quieras guardar el proyecto y ejecuta:

```bash
git clone https://github.com/EGJhon/SistemaDeHorariosUNFV.git
cd SistemaDeHorariosUNFV
```

*(Opcional: Si descargaste el código como archivo `.zip` desde GitHub, descomprímelo y abre la terminal dentro de la carpeta `SistemaDeHorariosUNFV`.)*

---

## 3. Construcción e Inicio de los Contenedores

En la raíz del proyecto (donde se encuentra el archivo `docker-compose.yml`), ejecuta:

```bash
docker compose up -d --build
```

La primera vez tomará unos minutos mientras descarga las imágenes base y construye el backend y el frontend. Al finalizar, se habrán iniciado 3 servicios:

| Servicio | Contenedor | Descripción | Puerto |
| :--- | :--- | :--- | :--- |
| `db` | `unfv_horarios_db` | Base de datos PostgreSQL 15 | `5432` |
| `web` | `unfv_horarios_web` | Backend Django + REST Framework | `8001` |
| `frontend` | `unfv_horarios_frontend` | Aplicación web React + Vite | `5173` |

Puedes comprobar que los tres contenedores están activos ejecutando:

```bash
docker compose ps
```

---

## 4. Inicialización de la Base de Datos y Carga de la Malla 2019

Una vez iniciados los contenedores, ejecuta las migraciones de Django y carga los datos iniciales (las **70 asignaturas oficiales de la Malla 2019**, **57 reglas de prerrequisitos**, aulas, horarios de prueba para `2026-1` y `2026-2`, docentes y estudiantes):

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_data
```

Al terminar `seed_data`, deberías ver en pantalla el mensaje:
> `¡Malla Curricular EPIS 2019 (70 cursos) y Horarios Reales cargados con éxito!`

---

## 5. Acceso al Sistema

Abre tu navegador web e ingresa a:

- **Aplicación Web (Principal):** [http://localhost:5173](http://localhost:5173)
- **Documentación API (Swagger):** [http://localhost:8001/api/docs/](http://localhost:8001/api/docs/)
- **Panel Interno Django:** [http://localhost:8001/admin/](http://localhost:8001/admin/)

---

## 6. Usuarios de Prueba para Evaluar el Sistema

### Perfil Administrador (Consejo de Facultad)
- **Usuario:** `admin`
- **Contraseña:** `admin123`
- **Funciones que puedes probar:**
  - Ver el **Horario General UNFV** por plan de estudios (`Malla 2019`), periodo (`2026-1`, `2026-2`), ciclo y sección.
  - Crear nuevos periodos académicos desde el botón **"Nuevo Periodo"** (ej. `2027-1`).
  - Importar horarios masivamente sin docentes desde **"Importar Horarios (CSV / Excel)"** usando la plantilla incluida (`plantilla_horarios_unfv.csv`) o los archivos `horarios_impar_2026_1.csv` / `horarios_par_2026_2.csv`.
  - Crear, editar o eliminar bloques horarios y asignar docentes manualmente.
  - Gestionar usuarios desde la pestaña **"Gestión de Usuarios"**.

### Perfil Docente
- **Usuarios disponibles:** `cmendoza`, `agutierrez`, `rtorres`, `pvega`, `framos`, `ecastro`
- **Contraseña (para todos):** `docente123`
- **Funciones que puedes probar:**
  - Consultar la carga lectiva semanal asignada (en horas académicas `h.a.` y horas cronológicas).
  - Elegir/reclamar bloques de horario disponibles sin traslapes.

### Perfil Estudiante
- **Estudiante 1 (Ciclo IV — Ciclos I, II y III aprobados):** `2021001001` / `estudiante123`
- **Estudiante 2 (Ciclo II — Ciclo I aprobado, con ampliación a 24 créditos):** `2022002002` / `estudiante123`
- **Estudiante 3 (Ciclo VI — Ciclos I al V aprobados):** `2023003003` / `estudiante123`
- **Funciones que puedes probar:**
  - Ver la malla curricular y el historial de notas aprobadas.
  - Ver únicamente los cursos habilitados según prerrequisitos aprobados.
  - Simular matrícula validando límite de créditos, cupos disponibles y ausencia de cruces de horario.

---

## 7. Verificación con Pruebas Automatizadas (Opcional)

Para ejecutar la suite completa de pruebas unitarias y reglas de negocio del backend:

```bash
docker compose exec web pytest
```

---

## 8. Comandos Útiles y Solución de Problemas

### Detener o volver a iniciar el sistema
- **Detener:**
  ```bash
  docker compose down
  ```
- **Volver a iniciar:**
  ```bash
  docker compose up -d
  ```

### Reiniciar todo desde cero (borrando la base de datos)
Si deseas limpiar completamente la base de datos y volver a cargar la información inicial:

```bash
docker compose down -v
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_data
```

### Problemas frecuentes
- **Error `failed to connect to the docker API`:** Verifica que **Docker Desktop** esté abierto y en ejecución antes de correr `docker compose`.
- **Puerto ocupado (`5173`, `8001` o `5432`):** Asegúrate de no tener otro servicio local (PostgreSQL local, otro Vite o Django) usando esos mismos puertos.
- **No se reflejan cambios visuales en el navegador:** Recarga la página forzando limpieza de caché con `Ctrl + F5`.
