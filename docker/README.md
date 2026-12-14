# Docker layout

## Arquitectura recomendada
La infraestructura persistente y el entorno de aplicacion se manejan ahora como dos proyectos Compose separados:

- `docker-compose.infra.yml`: servicios de datos compartidos y persistentes
- `docker-compose.yml`: servicios web y contenedores PHP usados por el workspace

Esto desacopla PostgreSQL, MySQL y Redis del ciclo de vida de VSCode Dev Containers. El Dev Container ya no arranca, recrea ni detiene la infraestructura.

## Servicios
### Infraestructura persistente
- `mysql`
- `postgresql`
- `redis`

### Aplicacion y workspace
- `php-nginx` + `nginx`
- `php-apache` + `apache`

Ambos proyectos se conectan a una red Docker compartida y estable:

- `php-projects-shared-services`

La red es externa a ambos proyectos Compose. Se crea una sola vez y luego ambos stacks la reutilizan.

## Volumenes de proyectos
Coloca tus proyectos PHP en el host:

- `./volumes-projects/nginx` para sitios servidos por Nginx
- `./volumes-projects/apache` para sitios servidos por Apache

### Seleccionar solo los proyectos necesarios

La seleccion se declara en `docker-compose.override.yml` (ignorado por Git), sin
scripts ni generadores. Crealo a partir del ejemplo y lista tus proyectos:

```bash
cp docker-compose.override.example.yml docker-compose.override.yml
```

```yaml
services:
  php-nginx:
    volumes:
      - ./volumes-projects/nginx/batch-nav/sync-bk:/var/www/nginx/batch-nav/sync-bk
      - ./volumes-projects/nginx/batch-nav/sync-bk:/var/www/workspace/batch-nav/sync-bk
  nginx:
    volumes:
      - ./volumes-projects/nginx/batch-nav/sync-bk:/var/www/nginx/batch-nav/sync-bk
```

Monta cada proyecto concreto, nunca `./volumes-projects/<stack>` completo. Montar
una carpeta incluye todo su contenido: usa `batch-nav/sync-bk`, no `batch-nav`, si
solo queres ese proyecto. Verifica que el directorio exista: con la sintaxis corta,
Docker crea un directorio vacio si la ruta del host no existe.

```bash
make config         # verifica la configuracion, sin iniciar contenedores
make nginx-up       # levanta el stack con los montajes declarados
```

Compose combina `docker-compose.override.yml` automaticamente y agrega estos
volumenes a los del Compose base; el dev container de Nginx usa el mismo archivo,
por lo que debe existir antes de abrirlo. El Compose base no monta proyectos por
seguridad.

Los proyectos conservan sus rutas `/var/www/nginx/<directorio>` o
`/var/www/apache/<directorio>`. Cada PHP solo recibe proyectos de su stack;
el workspace `/var/www/workspace` muestra los proyectos seleccionados como
subdirectorios. Abri el subdirectorio correspondiente para trabajar en un proyecto.
Los workers Reverb/queue existentes se activan solamente cuando su proyecto
esta seleccionado. No uses `--profile unselected`: es una reserva para los workers
inactivos. Los virtual hosts existentes no se generan ni se modifican; nuevos
proyectos requieren su configuracion web habitual.

Cambiar la seleccion no modifica los contenedores en ejecucion hasta volver a
levantarlos. Si quitaste un proyecto con workers que ya estaban corriendo,
usa `make app-down` antes de levantar la nueva seleccion; esto no detiene la
infraestructura compartida. Editar el override no reinicia contenedores.

## Volumenes de datos
Persistencia en host:

- MySQL: `./volumes-data/mysql`
- PostgreSQL: `./volumes-data/postgresql`
- Redis: `./volumes-data/redis`

Nota: los datos de PostgreSQL quedan atados a la version mayor del motor. Si `./volumes-data/postgresql` fue inicializado con PostgreSQL 17, el contenedor tambien debe correr con 17, o debes migrar/resetear esos datos antes de bajar a 16.

## Arranque recomendado
### 1. Levantar infraestructura
Este paso deja los servicios de datos fuera del control de VSCode. El target `make infra-up` crea primero la red compartida si hace falta.

```bash
docker compose -f docker-compose.infra.yml up -d
```

Si usas el comando directo en un host limpio, crea la red una vez antes:

```bash
docker network inspect php-projects-shared-services >/dev/null 2>&1 || docker network create --driver bridge php-projects-shared-services
```

Atajo equivalente:

```bash
make infra-up
```

### 2. Levantar el stack de aplicacion que necesites
Stack Nginx:

```bash
docker compose up -d --build php-nginx nginx
```

Atajo equivalente:

```bash
make nginx-up
```

Stack Apache:

```bash
docker compose up -d --build php-apache apache
```

Atajo equivalente:

```bash
make apache-up
```

Ambos stacks a la vez:

```bash
docker compose up -d --build php-nginx nginx php-apache apache
```

Atajo equivalente:

```bash
make app-up
```

### 3. Abrir VSCode Dev Container
El Dev Container solo administra el contenedor PHP y su web server asociado. Antes de arrancar, asegura automaticamente que la red `php-projects-shared-services` exista y levanta `mysql` + `postgresql` + `redis` desde `docker-compose.infra.yml`.

## Acceso desde el host
Los servicios de datos se publican solo en loopback del host para evitar exposicion innecesaria:

- PostgreSQL: `127.0.0.1:${POSTGRES_PORT:-5432}`
- MySQL: `127.0.0.1:${MYSQL_PORT:-3306}`
- Redis: `127.0.0.1:${REDIS_PORT:-6379}`

Para DBeaver y herramientas del host usa:

- Host: `127.0.0.1`
- PostgreSQL port: `5432`

Evita `localhost` si tu cliente intenta primero IPv6.

URLs web por defecto:

- Nginx (PHP `${NGINX_PHP_VERSION}`): `http://localhost:80`
- Apache (PHP `${APACHE_PHP_VERSION}`): `http://localhost:8080`

## Dev Containers (VSCode)
Configuraciones disponibles:

- [`.devcontainer/devcontainer.json`](../.devcontainer/devcontainer.json) -> `php-nginx` + `nginx`
- [`.devcontainer/apache-php74/devcontainer.json`](../.devcontainer/apache-php74/devcontainer.json) -> `php-apache` + `apache`

Ambas configuraciones usan:

- `shutdownAction: "none"` para que cerrar VSCode no detenga el stack
- `runServices` limitado al servicio PHP y su web server

Para usar ambos en paralelo, abre dos ventanas de VSCode y selecciona una configuracion distinta en cada una.

El repositorio de infraestructura sigue disponible en `/workspaces/<nombre-del-repo>`.

### Hosts de servicios dentro del dev container
Cuando entras al workspace con Dev Containers, `localhost` y `127.0.0.1` apuntan al contenedor `php-nginx` o `php-apache`, no al host ni a otros servicios Docker.

Usa estos hosts desde la app que corre dentro del dev container:

- PostgreSQL: `postgresql:5432`
- MySQL: `mysql:3306`
- Redis: `redis:6379`

Si el servicio corre en tu maquina host y no dentro de Docker Compose, usa:

- Host machine desde el dev container: `host.docker.internal`

Si una aplicacion funciona fuera del dev container con `127.0.0.1` pero falla dentro, normalmente solo hay que cambiar `DB_HOST` o el host equivalente al nombre del servicio Docker.

## PHP por version
Cada version de PHP tiene su propia carpeta:

- `docker/php/8.4.27/`
- `docker/php/8.2/`
- `docker/php/7.4.33/`

Cada una incluye:

- `Dockerfile` (multi-stage)
- `php.ini`
- `xdebug.ini`

Configuracion compartida de shell:

- `docker/php/common/shell/.zshrc`

## APIs BatchNav y backend

Nginx keeps the projects separate by hostname (including subdomains):

| Project | HTTP API | External Reverb endpoint | Manual Reverb port in `php-nginx` |
| --- | --- | --- | --- |
| `batch-nav/sync-bk` | `http://batchnav-api:${NGINX_PORT:-80}` | `ws://batchnav-api:${LARAVEL_REVERB_NGINX_PORT:-8081}` | `8081` |
| `BatchNav__Back__v2-NoExcuses` | `http://backend-api:${NGINX_PORT:-80}` | `ws://backend-api:${LARAVEL_REVERB_BACKEND_PORT:-8082}` | `8082` |

The external ports are repository `.env` variables. Nginx proxies both `/app/...`
and `/apps/...` on each HTTP API, plus the dedicated ports above. Its internal
port `8080` also routes by hostname. Add each hostname to `/etc/hosts` or local
DNS; `/etc/hosts` does not support wildcard entries.

Reverb and queue are **not Compose services**. Compose does not start, supervise,
or restart either process. Start them manually in the existing `php-nginx`
container, in separate terminals as needed:

```bash
# BatchNav Reverb
docker compose exec -w /var/www/nginx/batch-nav/sync-bk php-nginx php artisan reverb:start --host=0.0.0.0 --port=8081
# Backend Reverb
docker compose exec -w /var/www/nginx/BatchNav__Back__v2-NoExcuses php-nginx php artisan reverb:start --host=0.0.0.0 --port=8082
# Queue worker (repeat with the other project directory if needed)
docker compose exec -w /var/www/nginx/batch-nav/sync-bk php-nginx php artisan queue:work
```

Each application needs its own dependencies, Reverb credentials and broadcasting
configuration. For internal publishing, use `REVERB_HOST=127.0.0.1`,
`REVERB_SCHEME=http`, and `REVERB_PORT=8081` or `8082` respectively. Browser clients
use the external hostname/port or HTTP API WebSocket route. Queue workers use
the application's queue configuration and require no Nginx proxy. If both use
Redis, keep their Redis prefixes distinct. Clear stale Laravel configuration
caches before manually starting processes when configuration changes.

Removing Compose definitions does not remove already-created containers.
Existing worker containers are left untouched; removing them is a separate,
explicit runtime action. Do not run `--remove-orphans` unless that cleanup is
intended.

Configuration checks without starting or recreating services:

```bash
python3 -m unittest discover -s tests -v
docker compose config --quiet
```
