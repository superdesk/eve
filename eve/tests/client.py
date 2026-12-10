from quart.testing import QuartClient
from quart.testing.connections import TestHTTPConnection as QuartHTTPConnection
from werkzeug.datastructures import Headers
from werkzeug.test import EnvironBuilder


class HTTPConnection(QuartHTTPConnection):
    async def as_response(self):
        # Quart's response constructor otherwise replaces the wire Content-Length.
        length = self.headers.get("Content-Length")
        response = await super().as_response()
        if length is not None:
            response.headers["Content-Length"] = length
        else:
            response.headers.pop("Content-Length", None)
        return response


class LegacyFormClient(QuartClient):
    http_connection_class = HTTPConnection

    async def open(self, *args, **kwargs):
        headers = Headers(kwargs.pop("headers", None))
        content_type = kwargs.pop("content_type", None)
        if content_type:
            headers["Content-Type"] = content_type

        environ = kwargs.pop("environ_base", None)
        if environ:
            unsupported = set(environ) - {"REMOTE_ADDR"}
            if unsupported:
                raise ValueError(f"Unsupported WSGI environment keys: {unsupported}")
            if "REMOTE_ADDR" in environ:
                scope_base = dict(kwargs.get("scope_base") or {})
                scope_base["client"] = (environ["REMOTE_ADDR"], 0)
                kwargs["scope_base"] = scope_base

        data = kwargs.get("data")
        if isinstance(data, dict):
            builder = EnvironBuilder(
                method=kwargs.get("method", "GET"),
                data=data,
                content_type=headers.get("Content-Type"),
            )
            try:
                environ = builder.get_environ()
                kwargs["data"] = environ["wsgi.input"].read()
                if environ.get("CONTENT_TYPE"):
                    headers["Content-Type"] = environ["CONTENT_TYPE"]
            finally:
                builder.close()
        kwargs["headers"] = headers
        return await super().open(*args, **kwargs)
