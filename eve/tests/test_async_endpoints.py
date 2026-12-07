import unittest
from pathlib import Path
from unittest.mock import MagicMock

from quart import Quart, request

from eve import Eve
from eve.methods.common import ratelimit


class TestAsyncEndpoints(unittest.IsolatedAsyncioTestCase):
    async def test_home_endpoint(self):
        app = Eve(settings=str(Path(__file__).with_name("test_settings.py")))

        response = await app.test_client().get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("_links", await response.get_json())

    async def test_home_endpoint_rate_limit(self):
        app = Eve(settings=str(Path(__file__).with_name("test_settings.py")))
        app.config["RATE_LIMIT_GET"] = (1, 60)
        app.redis = MagicMock()
        app.redis.pipeline.return_value.execute.side_effect = [(1,), (2,)]
        client = app.test_client()

        first = await client.get("/")
        second = await client.get("/")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.headers["X-RateLimit-Remaining"], "0")
        self.assertEqual(second.status_code, 429)

    async def test_rate_limit_preserves_synchronous_views(self):
        app = Quart(__name__)

        @app.get("/")
        @ratelimit()
        def index():
            return "ok"

        response = await app.test_client().get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(await response.get_data(as_text=True), "ok")

    async def test_method_override_respects_configuration(self):
        app = Eve(settings=str(Path(__file__).with_name("test_settings.py")))

        @app.route("/method-override-test", methods=["GET", "POST"])
        async def method():
            return request.method

        client = app.test_client()
        headers = {"X-HTTP-Method-Override": "POST"}
        response = await client.get("/method-override-test", headers=headers)
        self.assertEqual(await response.get_data(as_text=True), "POST")

        app.config["ALLOW_OVERRIDE_HTTP_METHOD"] = False
        response = await client.get("/method-override-test", headers=headers)
        self.assertEqual(await response.get_data(as_text=True), "GET")
