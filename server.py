"""DNA Intelligence Lab web server.  Run:  python server.py   then open http://127.0.0.1:8000"""

import importlib
import json
import logging
import mimetypes
import os
import threading
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import copilot
import lab_api

# Windows can map .js to text/plain in the registry, which blocks ES modules.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("font/woff2", ".woff2")

MAX_BODY = 200_000
VIEWS = {"analyze": lab_api.analyze_view, "compare": lab_api.compare_view,
         "model": lab_api.model_view, "report": lab_api.report_view}


class BadRequest(ValueError):
    """The request itself is malformed, as opposed to a sequence or pattern that fails validation (422)."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _refuse(error):
    return JSONResponse({"error": str(error)}, getattr(error, "status", 422))


async def _body(request):
    # Requiring JSON forces a CORS preflight, so another website cannot post here and spend the API key.
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise BadRequest(415, "Send the request as JSON, with the header Content-Type: application/json.")
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise BadRequest(413, f"That input is too large. The limit is {MAX_BODY:,} bytes.")
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise BadRequest(400, "The request body is not valid JSON.") from None
    if not isinstance(body, dict):
        raise BadRequest(400, "The request body must be a JSON object, such as {\"sequence\": \"ATGC\"}.")
    return body


async def api(request):
    view = VIEWS.get(request.path_params["name"])
    if view is None:
        return JSONResponse({"error": "Not found."}, 404)
    try:
        return JSONResponse(await run_in_threadpool(view, await _body(request)))
    except ValueError as error:
        return _refuse(error)
    except Exception:
        logging.exception("API error")
        return JSONResponse({"error": "The server could not finish that request."}, 500)


async def chat(request):
    try:
        source, stream = await copilot.reply(await _body(request))
    except ValueError as error:
        return _refuse(error)
    except Exception:
        logging.exception("Copilot error")
        return JSONResponse({"error": "The Copilot could not answer. Try again."}, 500)
    return StreamingResponse(stream, media_type="text/plain; charset=utf-8",
                             headers={"X-Copilot": source, "Cache-Control": "no-store"})


app = Starlette(
    routes=[
        Route("/api/copilot", chat, methods=["POST"]),
        Route("/api/{name}", api, methods=["POST"]),
        Mount("/", StaticFiles(directory=Path(__file__).parent / "lab", html=True)),
    ],
    # Only this computer by default; render.yaml opens it to every hostname.
    middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(","))],
)

def _warm_up():
    """Load the Claude library now: it takes seconds, and the first question should not wait for it."""
    try:
        importlib.import_module("anthropic")
    except ImportError:
        pass  # the Copilot answers in local mode without it


if __name__ == "__main__":
    threading.Thread(target=_warm_up, daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
