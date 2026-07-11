"""
Locust load test for the news list API (advanced requirement 5).

Drives the ``/api/news/`` endpoint to demonstrate it can sustain 100 QPS.

Install and run (headless, 30s, targeting 100 req/s):

    pip install locust
    locust -f locustfile.py --headless \
        --host http://127.0.0.1:8000 \
        --users 200 --spawn-rate 50 --run-time 30s

To pin the request rate to exactly 100 QPS regardless of user count, this
file uses a constant_throughput wait time of 0.5 req/s per user, so 200 users
== 100 req/s. Adjust the user count to change the offered load.
"""
from locust import HttpUser, task, constant_throughput


class NewsListUser(HttpUser):
    # 0.5 requests/second per user; 200 users => 100 QPS total.
    wait_time = constant_throughput(0.5)

    @task
    def list_news(self):
        # name= groups all hits under one entry in the stats table.
        self.client.get("/api/news/", name="/api/news/")
