#!/usr/bin/env python3
"""
Standalone load test for the news list API (advanced requirement 5).

Proves the ``/api/news/`` endpoint can sustain a target request rate (100 QPS
by default) for a fixed duration, using only the Python standard library so it
runs anywhere without extra dependencies.

The generator is *open loop*: it fires requests at a fixed target rate rather
than waiting for each response, so a slow server shows up as growing latency /
errors instead of silently throttling the offered load.

Usage:
    python qps_test.py --url http://127.0.0.1:8000/api/news/ --qps 100 --duration 30

Exit code is 0 when the achieved rate and success ratio meet the target, 1
otherwise -- handy for CI.
"""
import argparse
import statistics
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def make_request(url, timeout):
    """Perform one GET request. Returns (ok, latency_seconds)."""
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            resp.read()
            ok = 200 <= resp.status < 300
    except Exception:
        ok = False
    return ok, time.perf_counter() - start


def run(url, qps, duration, timeout, workers):
    interval = 1.0 / qps
    total_planned = int(qps * duration)

    latencies = []
    successes = 0
    failures = 0
    lock = threading.Lock()

    def record(future_result):
        nonlocal successes, failures
        ok, latency = future_result
        with lock:
            if ok:
                successes += 1
                latencies.append(latency)
            else:
                failures += 1

    print("Target: {} QPS for {}s ({} requests) -> {}".format(
        qps, duration, total_planned, url))
    print("Warming up / running...\n")

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i in range(total_planned):
            # Pace the submissions so we offer a steady `qps` rate.
            target_time = start + i * interval
            now = time.perf_counter()
            if target_time > now:
                time.sleep(target_time - now)
            fut = pool.submit(make_request, url, timeout)
            fut.add_done_callback(lambda f: record(f.result()))
        pool.shutdown(wait=True)
    elapsed = time.perf_counter() - start

    completed = successes + failures
    achieved_qps = completed / elapsed if elapsed else 0.0
    success_ratio = successes / completed if completed else 0.0

    print("Results")
    print("-------")
    print("  duration        : {:.2f} s".format(elapsed))
    print("  requests sent   : {}".format(completed))
    print("  successes       : {}".format(successes))
    print("  failures        : {}".format(failures))
    print("  achieved QPS    : {:.1f}".format(achieved_qps))
    print("  success ratio   : {:.1%}".format(success_ratio))
    if latencies:
        latencies.sort()
        print("  latency avg     : {:.1f} ms".format(1000 * statistics.mean(latencies)))
        print("  latency p50     : {:.1f} ms".format(1000 * _percentile(latencies, 50)))
        print("  latency p95     : {:.1f} ms".format(1000 * _percentile(latencies, 95)))
        print("  latency p99     : {:.1f} ms".format(1000 * _percentile(latencies, 99)))
        print("  latency max     : {:.1f} ms".format(1000 * latencies[-1]))

    # Pass when we actually sustained close to the target rate with few errors.
    passed = achieved_qps >= qps * 0.95 and success_ratio >= 0.99
    print("\n{}".format("PASS" if passed else "FAIL"))
    return 0 if passed else 1


def _percentile(sorted_values, pct):
    if not sorted_values:
        return 0.0
    k = (len(sorted_values) - 1) * (pct / 100.0)
    lo = int(k)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = k - lo
    return sorted_values[lo] * (1 - frac) + sorted_values[hi] * frac


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8000/api/news/',
                        help='News list endpoint to hit')
    parser.add_argument('--qps', type=int, default=100, help='Target requests per second')
    parser.add_argument('--duration', type=int, default=30, help='Test duration in seconds')
    parser.add_argument('--timeout', type=float, default=10.0, help='Per-request timeout (s)')
    parser.add_argument('--workers', type=int, default=200,
                        help='Max concurrent in-flight requests')
    args = parser.parse_args()
    sys.exit(run(args.url, args.qps, args.duration, args.timeout, args.workers))


if __name__ == '__main__':
    main()
