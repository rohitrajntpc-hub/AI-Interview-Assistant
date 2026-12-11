from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_MULTIPART_BYTES = MAX_PDF_BYTES + 64 * 1024
MAX_JSON_BYTES = 128 * 1024


class RequestLimits:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PATCH", "DELETE"}:
            await self.app(scope, receive, send)
            return

        limit = MAX_MULTIPART_BYTES if scope["path"] == "/resume/upload" else MAX_JSON_BYTES

        async def too_large():
            await JSONResponse({"detail": "The request body is too large."}, status_code=413)(scope, receive, send)

        for name, value in scope["headers"]:
            if name == b"content-length":
                try:
                    if int(value) > limit:
                        await too_large()
                        return
                except ValueError:
                    await JSONResponse({"detail": "Invalid request length."}, status_code=400)(scope, receive, send)
                    return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > limit:
                await too_large()
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        returned = False

        async def replay() -> Message:
            nonlocal returned
            if returned:
                return await receive()
            returned = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)
