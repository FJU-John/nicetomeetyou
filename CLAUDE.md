# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A take-home exercise ("nice to meet you") with a base spec plus five 進階要求 (advanced
requirements) — see `README.md` for the full checklist in Chinese. It scrapes NBA focus news
from `https://nba.udn.com/nba/index?gr=www`, stores it via a Django/DRF API, and renders it on a
minimal static frontend. Three independent, separately-run components, no shared package/build
tooling between them:

- `nba_scrapy/` — Scrapy project that crawls the news page and POSTs each item to the Django API.
- `nba_focus/nba_focus/` — Django + Django REST Framework project (API + DB).
- `nba_front/` — a single static `index.html` that polls the API and renders the list (plain XHR,
  no build step, no framework).
- `nba_focus/loadtest/` — load-testing tools for 進階要求 5 (see below).

Status per the last commits: everything is implemented except 進階要求 3 (Websocket push to the
frontend on new news — the frontend currently just polls the REST API via `XMLHttpRequest`).
進階要求 5 (100 QPS load test) was completed most recently.

## Running the pieces

There is no top-level dependency manifest tying the three projects together; each has its own
Python environment/requirements.

### Django API (`nba_focus/nba_focus/`)

```bash
cd nba_focus/nba_focus
python manage.py runserver          # dev server (single-threaded)
python manage.py migrate            # apply migrations in focus/migrations/
python manage.py test               # run Django tests (focus/tests.py is currently empty boilerplate)
```

Settings live in `nba_focus/nba_focus/nba_focus/settings.py`: SQLite DB at
`nba_focus/nba_focus/db.sqlite3`, `CORS_ORIGIN_ALLOW_ALL = True`, `DEBUG = True`. The `focus` app
holds the `News` model; the `api` app (installed as a bare Python package, not a Django app in
`INSTALLED_APPS`) holds the DRF viewset/serializer/routes.

For load testing, serve with a multi-worker WSGI server instead of `runserver`:

```bash
pip install gunicorn
gunicorn nba_focus.wsgi:application --bind 0.0.0.0:8000 --workers 4
```

### Scrapy crawler (`nba_scrapy/`)

```bash
cd nba_scrapy
scrapy crawl quotes                 # single crawl; spider name is "quotes" (see spiders/quotes_spider.py)
python scheduling.py                # loops "scrapy crawl quotes" every 60s (進階要求 2: scheduled crawling)
```

The spider parses `news_body` list items into `{title, url, time}` and POSTs each one to
`http://127.0.0.1:8000/api/news/` — the Django API must be running locally first, and the URL is
hardcoded (not configurable via settings/env).

### Frontend (`nba_front/`)

`nba_front/index.html` is a static file with no build step — open it directly or serve it with any
static file server. It fetches `http://127.0.0.1:8000/api/news/` on load and does not auto-refresh
or listen for pushes (progress note above: this is where the still-missing Websocket requirement
would plug in).

### Load test (`nba_focus/loadtest/`, 進階要求 5)

Full details in `nba_focus/loadtest/README.md`. Two independent options, run against a live server:

```bash
# Option A: stdlib-only script, exits 0/1 for CI (pass = >=95% of target QPS, >=99% success)
python nba_focus/loadtest/qps_test.py --url http://127.0.0.1:8000/api/news/ --qps 100 --duration 30

# Option B: Locust (pip install -r nba_focus/loadtest/requirements-loadtest.txt)
locust -f nba_focus/loadtest/locustfile.py --headless --host http://127.0.0.1:8000 \
    --users 200 --spawn-rate 50 --run-time 30s
```

## Architecture notes

- **Model**: `News` (`nba_focus/nba_focus/focus/models.py`) uses the news `title` as the primary
  key (`CharField(primary_key=True)`) rather than an auto-incrementing id — duplicate titles from
  re-crawls overwrite rather than duplicate.
- **API caching (進階要求 5)**: `NewsViewSet.list()` in `nba_focus/nba_focus/api/views.py` serves
  the news list from Django's cache framework (`NEWS_LIST_CACHE_KEY`, 5s TTL) instead of hitting
  the DB/serializer on every request, so the endpoint can sustain the 100 QPS test. Any
  create/update/delete on the viewset explicitly invalidates that cache key
  (`perform_create`/`perform_update`/`perform_destroy`) so newly-scraped news still appears within
  the TTL window rather than being stale for longer.
- **Data flow**: `nba_scrapy` spider → HTTP POST → Django `api` app (`focus.models.News` via DRF
  router at `/api/news/`) → `nba_front` polls the same endpoint with GET.
- **No auth/permissions**: the DRF `NewsViewSet` is a plain `ModelViewSet` with no permission
  classes, and CORS is wide open — this is a demo, not a hardened deployment.
