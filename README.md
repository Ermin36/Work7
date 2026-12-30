# Work7 — платформа онлайн-обучения

Учебный проект на Django 6.1 / Django REST Framework: курсы, уроки, пользователи и платежи через Stripe. API авторизуется по JWT, фоновые задачи выполняются Celery, кеш и брокер сообщений — Redis, база данных — PostgreSQL.

## Технологии

- Python 3.13, Django 6.1, Django REST Framework
- PostgreSQL 16 (psycopg2-binary)
- Redis 7 (кеш + брокер и бэкенд Celery)
- Celery + django-celery-beat (периодические задачи)
- JWT (rest_framework_simplejwt)
- drf-yasg (Swagger / ReDoc)

## Быстрый запуск (Docker — рекомендуемый способ)

### 1. Склонируйте репозиторий

```bash
git clone https://github.com/Ermin36/Work7.git
cd Work7
git checkout main
```

### 2. Создайте файл .env

В корне проекта лежит пример `.env.example`. Скопируйте его и заполните:

```bash
cp .env.example .env
```

Что заполнить обязательно:

| Переменная          | Описание                                             | Пример                  |
|---------------------|------------------------------------------------------|-------------------------|
| `DJANGO_SECRET`     | Секретный ключ Django                                | `change-me-...`         |
| `DATABASE_NAME`     | Имя базы данных                                      | `work7`                 |
| `DATABASE_USER`     | Пользователь БД                                      | `admin`                 |
| `DATABASE_PASSWORD` | Пароль БД                                            | `admin`                 |
| `DATABASE_HOST`     | Хост БД. **Для Docker — `db`**                       | `db`                    |
| `DATABASE_PORT`     | Порт БД                                              | `5432`                  |
| `STRIPE_API_KEY`    | Секретный ключ Stripe (тестовый `sk_test_...`)       | `sk_test_...`           |
| `SITE_URL`          | Адрес приложения                                     | `http://localhost:8000` |
| `REDIS_URL`         | Адрес Redis. **Для Docker — `redis://redis:6379/1`** | `redis://redis:6379/1`  |

### 3. Соберите и запустите контейнеры

В корне проекта должны лежать `Dockerfile` и `docker-compose.yml` (см. репозиторий). Затем:

```bash
docker compose up --build
```

При первом запуске автоматически выполнятся миграции, поднимутся:

- **web** — Django-приложение на `http://localhost:8000`
- **db** — PostgreSQL
- **redis** — Redis
- **celery** — воркер фоновых задач
- **celery-beat** — планировщик периодических задач

### 4. Создайте суперпользователя

В другом терминале:

```bash
docker compose exec web python manage.py createsuperuser
```

Вход — по email (`USERNAME_FIELD = 'email'`).

### 5. Проверьте, что всё работает

- Админка: `http://localhost:8000/admin/`
- Swagger: `http://localhost:8000/swagger/`
- ReDoc: `http://localhost:8000/redoc/`

## Авторизация в API

1. Получите пару токенов:

```bash
curl -X POST http://localhost:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "пароль"}'
```

2. Используйте access-токен в заголовке:

```
Authorization: Bearer <access_token>
```

Access-токен живёт 15 минут, refresh — 1 день. Обновление: `POST /api/token/refresh/`.

## Запуск без Docker (локально)

1. Установите Python 3.12+ и PostgreSQL, Redis — локально или в отдельных контейнерах.
2. Создайте виртуальное окружение и зависимости:

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

3. Заполните `.env`. Для локального запуска: `DATABASE_HOST=localhost`, `REDIS_URL=redis://localhost:6379/1`.
4. Миграции и запуск:

```bash
python manage.py migrate
python manage.py runserver
```

5. Отдельно (для фоновых задач):

```bash
celery -A config worker -l info
celery -A config beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

## Полезные команды

```bash
# миграции
docker compose exec web python manage.py migrate

# создать суперпользователя
docker compose exec web python manage.py createsuperuser

# собрать статику
docker compose exec web python manage.py collectstatic

# остановить всё
docker compose down

# остановить и удалить данные базы
docker compose down -v

# логи сервиса
docker compose logs -f web
docker compose logs -f celery
```

## Периодические задачи

Celery Beat по расписанию блокирует пользователей, не проявлявших активность (задача `users.tasks.block_inactive_users`, запуск ежедневно в 03:00 по Europe/Moscow). Расписание хранится в `CELERY_BEAT_SCHEDULE` в `config/settings.py`.

## Платежи (Stripe)

Оплата выполняется в тестовом режиме Stripe: продукт → цена → checkout session. Ключ задаётся переменной `STRIPE_API_KEY`. Тестовые карты для проверок — из документации Stripe (например, `4242 4242 4242 4242`).

## Структура проекта

```
Work7/
├── config/          # настройки Django, urls, celery
├── users/           # пользователи, JWT, платежи, задачи Celery
├── materials/       # курсы и уроки
├── media/           # загружаемые файлы (аватары и т.д.)
├── static/          # статика
├── manage.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example     # шаблон переменных окружения
└── .dockerignore
```
