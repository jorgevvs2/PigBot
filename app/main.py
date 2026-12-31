from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.web.api import private, public

FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "dist"

app = FastAPI(title="Pig Bot", docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(public)
app.include_router(private)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


if FRONTEND.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(404, "Não encontrado.")
        icon = FRONTEND / "icon.svg"
        # Without this, browsers may keep opening an old version of the site after a deploy.
        # The files in /assets have a hash in their names, so only the page needs it.
        return FileResponse(
            icon if path == "icon.svg" else FRONTEND / "index.html",
            headers={"Cache-Control": "no-cache"},
        )
