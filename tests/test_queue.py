import threading
import time
import unittest
from unittest import mock

import app as neurax_app
from core import queue as llm_queue


class TestConcurrencyQueue(unittest.TestCase):
    def test_limiter_queues_and_releases_cleanly(self):
        limiter = llm_queue.LLMConcurrencyLimiter(max_concurrent=1, max_queue=2, default_timeout=2.0)
        limiter.acquire()
        self.assertEqual(limiter.status()["active"], 1)

        acquired = threading.Event()

        def waiter():
            limiter.acquire()
            acquired.set()
            limiter.release()

        t = threading.Thread(target=waiter)
        t.start()
        time.sleep(0.05)
        self.assertFalse(acquired.is_set())
        self.assertEqual(limiter.status()["waiting"], 1)

        limiter.release()
        t.join(timeout=2.0)
        self.assertTrue(acquired.is_set())
        status = limiter.status()
        self.assertEqual(status["active"], 0)
        self.assertEqual(status["waiting"], 0)
        self.assertEqual(status["total_served"], 2)

    def test_limiter_rejects_when_queue_full_and_times_out(self):
        limiter = llm_queue.LLMConcurrencyLimiter(max_concurrent=1, max_queue=0, default_timeout=0.1)
        limiter.acquire()
        with self.assertRaises(llm_queue.QueueFullError):
            limiter.acquire()
        limiter.release()
        self.assertEqual(limiter.status()["total_rejected"], 1)

        limiter2 = llm_queue.LLMConcurrencyLimiter(max_concurrent=1, max_queue=1, default_timeout=0.05)
        limiter2.acquire()
        with self.assertRaises(llm_queue.QueueTimeoutError):
            limiter2.acquire(timeout=0.05)
        limiter2.release()
        self.assertEqual(limiter2.status()["total_timed_out"], 1)

    def test_queue_status_and_429_route(self):
        neurax_app.app.config["TESTING"] = True
        client = neurax_app.app.test_client()
        status_resp = client.get("/queue/status")
        self.assertEqual(status_resp.status_code, 200)
        body = status_resp.get_json()
        self.assertIn("active", body)
        self.assertIn("max_concurrent", body)

        busy_limiter = llm_queue.LLMConcurrencyLimiter(max_concurrent=1, max_queue=0, default_timeout=0.1)
        busy_limiter.acquire()
        try:
            with mock.patch.object(llm_queue, "get_limiter", return_value=busy_limiter):
                resp = client.post("/chat", json={"message": "Explain photosynthesis in detail please", "memory": False})
                self.assertEqual(resp.status_code, 429)
                self.assertIn("queue", resp.get_json())
        finally:
            busy_limiter.release()


if __name__ == "__main__":
    unittest.main()
