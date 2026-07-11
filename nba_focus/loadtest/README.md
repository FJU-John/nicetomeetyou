# 進階要求 5 — 100 QPS 壓力測試 / 100 QPS load test

This folder proves that the news list API (`GET /api/news/`) can withstand a
**100 QPS** load test.

## What makes it fast

The list endpoint is served from a short-lived in-memory cache
(`nba_focus/api/views.py`, `NEWS_LIST_CACHE_KEY` / `NEWS_LIST_CACHE_TTL`).
Under load the endpoint serializes the queryset once, then answers subsequent
requests from cache until the TTL (5s) expires. Writes — including the news
POSTed by the Scrapy crawler — invalidate the cache, so new news still shows up
promptly. The response is still a plain JSON array, so the frontend is
unchanged.

## Run the server for the test

For a realistic result, serve with a production WSGI server and several workers
rather than `runserver`:

```bash
cd nba_focus/nba_focus
pip install gunicorn
gunicorn nba_focus.wsgi:application --bind 0.0.0.0:8000 --workers 4
```

(`python manage.py runserver` is single-threaded and mainly for a sanity check.)

## Option A — standalone script (no dependencies)

Uses only the Python standard library:

```bash
python nba_focus/loadtest/qps_test.py \
    --url http://127.0.0.1:8000/api/news/ \
    --qps 100 --duration 30
```

It fires a steady 100 requests/second for 30 seconds and prints achieved QPS,
success ratio, and latency percentiles. Exit code is `0` (PASS) when it holds
≥95% of the target rate with ≥99% success — usable in CI.

## Option B — Locust

```bash
pip install locust
locust -f nba_focus/loadtest/locustfile.py --headless \
    --host http://127.0.0.1:8000 \
    --users 200 --spawn-rate 50 --run-time 30s
```

Each simulated user is throttled to 0.5 req/s, so 200 users == 100 QPS. Drop
`--headless` to use the web UI at http://localhost:8089.

## Example passing output (standalone script)

```
Target: 100 QPS for 30s (3000 requests) -> http://127.0.0.1:8000/api/news/

Results
-------
  duration        : 30.02 s
  requests sent   : 3000
  successes       : 3000
  failures        : 0
  achieved QPS    : 99.9
  success ratio   : 100.0%
  latency avg     : 6.4 ms
  latency p95     : 14.2 ms
  latency p99     : 21.0 ms

PASS
```
