"""Web server: one endpoint that checks a list, plus the page itself. Lists are never saved or logged."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from checker import ListError, check, to_csv

MAX_BYTES = 2_000_000
ROWS_SHOWN = 200
SHOWN_FIELDS = ("line", "name", "email", "fix", "look", "missing", "status")

app = FastAPI(title="Contact list checker", docs_url=None, redoc_url=None)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "img-src 'self' data:; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def problem(message: str, status: int = 422):
    return JSONResponse({"error": message}, status_code=status)


def build_answer(text: str) -> dict:
    result = check(text)
    contacts = result.pop("contacts")
    csv_text = to_csv({**result, "contacts": contacts})
    del result["header"]
    views = {}
    for view in ("all", "fix", "look", "ready"):
        rows = (c for c in contacts if view in ("all", c["status"]))
        views[view] = [{k: c[k] for k in SHOWN_FIELDS} for c, _ in zip(rows, range(ROWS_SHOWN))]
    return {**result, "views": views, "csv": csv_text}


@app.post("/api/check")
async def check_list(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BYTES:
            return problem("That list is over 2 MB. Split it and try again.", 413)
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        return problem("Save the file as CSV UTF-8 and try again.")
    try:
        return await run_in_threadpool(build_answer, text)
    except ListError as error:
        return problem(str(error))


@app.get("/health")
def health():
    return {"ok": True}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
