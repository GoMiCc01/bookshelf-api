# Bookshelf API

Курсовий проєкт з дисципліни «Мережні інформаційні технології».
Коваль Олександр, група КІСК-11, НУ «Львівська політехніка», 2026.

Bookshelf API веде особисту полицю книжок: що хочу прочитати, що читаю зараз, на якій сторінці зупинився,
оцінки, нотатки й цитати, статистика за рік. Дані про книжки (назва, автори, обкладинка, кількість сторінок)
підтягуються з відкритого API [Open Library](https://openlibrary.org/developers/api).

| | Адреса |
|---|---|
| API | https://api.oleksandr-koval.politechlinux.webuniverseua.com |
| Swagger (документація, можна пробувати запити) | https://api.oleksandr-koval.politechlinux.webuniverseua.com/docs |
| Вебінтерфейс | https://oleksandr-koval.politechlinux.webuniverseua.com/books/ |

## Як це працює

```
браузер / curl ──HTTPS:443──► Nginx ──HTTP 127.0.0.1:8001──► uvicorn + FastAPI ──► SQLite
                              (TLS, Let's Encrypt)                    │
                                                                      └──HTTPS──► openlibrary.org (з кешем)
```

* **Nginx** приймає запити на `api.<домен>`, розшифровує TLS і за шляхом передає їх застосунку
  (`/v1/...` і службові ендпоінти йдуть на порт 8001, решта лишилась за API лабораторної 5).
  HTTP на порту 80 переадресовується на HTTPS (301).
* **Застосунок** слухає тільки `127.0.0.1:8001`, тож напряму з інтернету до нього не дістатися.
  Запускається як служба systemd `bookshelf-api` від окремого користувача `bookshelf`.
* **База** SQLite у `/var/lib/bookshelf-api/bookshelf.db`.

## Автентифікація

Усі основні ендпоінти вимагають ключ у заголовку `X-API-Key`. Немає ключа або він невірний: `401`.

```bash
curl -H "X-API-Key: bks_..." https://api.oleksandr-koval.politechlinux.webuniverseua.com/v1/books
```

Ключі створює адміністратор на сервері (`manage.py create-key`). У базі лежить лише SHA-256 хеш ключа,
сам ключ показується один раз під час створення. Кожен ключ бачить лише свої книжки.

**Ліміт:** у кожного ключа свій ліміт запитів за хвилину (типово 60). Понад ліміт: `429` і заголовок
`Retry-After`. У кожній відповіді є `X-RateLimit-Limit` і `X-RateLimit-Remaining`.

**Журнал:** кожен запит записується в таблицю `request_log` (id ключа, час, метод, шлях, код, тривалість, IP).
Свої останні запити можна подивитись через `GET /v1/logs`.

## Карта ендпоінтів

Динамічна карта: `GET /endpoints` (будується з маршрутів застосунку) і Swagger на `/docs`.

### Службові (без ключа, не входять до 10 обов'язкових)

| Метод | Шлях | Що повертає |
|---|---|---|
| GET | `/health` | `{"status":"ok","uptime_seconds":…}` |
| GET | `/version` | версія з файлу `VERSION` і git-коміт, визначений автоматично |
| GET | `/endpoints` | перелік усіх ендпоінтів з описом |
| GET | `/docs` | Swagger UI |
| GET | `/openapi.json` | специфікація OpenAPI 3 |

### Основні (потрібен `X-API-Key`), 17 штук

| Метод | Шлях | Опис |
|---|---|---|
| GET | `/v1/me` | поточний ключ: назва, ліміт, скільки лишилось |
| GET | `/v1/logs?limit=` | останні запити цього ключа |
| GET | `/v1/books?status=&q=&sort=&limit=&offset=` | список книжок з фільтрами |
| POST | `/v1/books` | додати книжку вручну `{title, authors?, pages?, status?, rating?, …}` |
| GET | `/v1/books/{id}` | одна книжка |
| PATCH | `/v1/books/{id}` | змінити поля (статус, оцінка, дати…) |
| PUT | `/v1/books/{id}/progress` | `{current_page}`: на якій сторінці зупинився |
| DELETE | `/v1/books/{id}` | видалити |
| GET | `/v1/books/{id}/notes` | нотатки й цитати до книжки |
| POST | `/v1/books/{id}/notes` | додати `{kind: note\|quote, text, page?}` |
| DELETE | `/v1/notes/{id}` | видалити нотатку |
| GET | `/v1/search?q=&author=&limit=` | пошук в Open Library |
| GET | `/v1/isbn/{isbn}` | видання за ISBN з Open Library |
| POST | `/v1/books/import` | `{isbn, status?}`: додати книжку за ISBN, дані з Open Library |
| GET | `/v1/books/{id}/similar` | інші книжки того ж автора, яких ще нема на полиці |
| GET | `/v1/stats/summary` | книжки за статусами, сторінки, середня оцінка, топ авторів |
| GET | `/v1/stats/yearly?year=&goal=` | прочитане по місяцях і прогрес до річної мети |

Статуси книжки: `want`, `reading`, `finished`, `abandoned`. Дати початку і завершення ставляться
автоматично при зміні статусу; при оновленні прогресу книжка сама переходить у `reading`, а на
останній сторінці в `finished`.

Приклад:

```bash
K="X-API-Key: bks_..."
A=https://api.oleksandr-koval.politechlinux.webuniverseua.com
curl -s -H "$K" -H 'Content-Type: application/json' -d '{"isbn":"9780441172719"}' $A/v1/books/import
# 201 {"id":1,"title":"Dune","authors":"Frank Herbert","pages":535,"status":"want",…}
curl -s -X PUT -H "$K" -H 'Content-Type: application/json' -d '{"current_page":120}' $A/v1/books/1/progress
# {"status":"reading","progress_percent":22.4,"started_on":"2026-12-09",…}
```

## Зовнішнє джерело: Open Library

Пошук, дані за ISBN і схожі книжки беруться з `openlibrary.org` (ключ не потрібен).
Відповіді кешуються в таблиці `ol_cache` на добу. Якщо Open Library не відповідає (таймаут 15 с):

* є кеш, навіть старий: повертаємо його з `"source": "stale-cache"`;
* кешу нема: `503` з поясненням.

Полиця, нотатки і статистика від Open Library не залежать і працюють далі.

## Версія

`GET /version` бере номер версії з файлу `VERSION`, а хеш коміту отримує командою `git rev-parse HEAD`
під час запуску сервісу (`bookshelf/version.py`). Після `deploy.sh` (git pull + перезапуск) там одразу
новий хеш, нічого вручну не вписується.

## Запуск локально

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python manage.py create-key "me"          # запам'ятайте ключ
.venv/bin/python -m bookshelf                        # http://127.0.0.1:8001/docs
.venv/bin/python -m pytest -q                        # тести (Open Library підміняється заглушкою)
```

Вебінтерфейс локально: відкрити `web/index.html?api=http://127.0.0.1:8001` через будь-який статичний сервер
і додати його адресу в `BOOKSHELF_CORS_ORIGINS`.

## Розгортання

* `deploy/setup.sh`: перше встановлення (користувач `bookshelf`, клон у `/opt/bookshelf-api`, venv, systemd).
* `deploy/deploy.sh`: оновлення з git, перезапуск і перевірка `/version`.
* `deploy/nginx-api.conf`: сервер `api.<домен>` (HTTPS, проксі на 8001).
* `deploy/nginx-web-location.conf`: `location /books/` для вебінтерфейсу на основному домені.
* `deploy/bookshelf-api.service`: юніт systemd.

Сертифікат Let's Encrypt один на основний домен і `api.`, продовжується автоматично (`certbot.timer`).

## Структура

```
bookshelf/
  main.py         FastAPI-застосунок, CORS, middleware
  config.py       налаштування зі змінних середовища
  db.py           схема SQLite і з'єднання
  auth.py         ключі API, перевірка X-API-Key
  ratelimit.py    ліміт запитів (ковзне вікно 60 с)
  reqlog.py       журнал запитів
  openlibrary.py  клієнт Open Library з кешем
  version.py      версія і git-коміт
  books.py        логіка книжок (статуси, дати, прогрес)
  schemas.py      моделі запитів/відповідей
  routers/        ендпоінти: service, account, books, notes, catalog, stats
web/index.html    вебінтерфейс
manage.py         створення/відкликання ключів
tests/            інтеграційні тести
deploy/           systemd, Nginx, скрипти
```
