"""CallTime server — Cloud Run entry point.

Serves the stripboard dashboard at / and a small JSON API under /api/*.
The ADK agent API is mounted by get_fast_api_app (dev UI off; use
`adk web` separately during development).
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()

import uvicorn  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from google.adk.cli.fast_api import get_fast_api_app  # noqa: E402
from pydantic import BaseModel  # noqa: E402

SESSION_SERVICE_URI = "sqlite+aiosqlite:///./sessions.db"

app: FastAPI = get_fast_api_app(
    agents_dir=str(ROOT),
    session_service_uri=SESSION_SERVICE_URI,
    allow_origins=["*"],
    web=False,
)

# Imported after env is loaded.
from calltime_agent import runner as agent_runner  # noqa: E402
from calltime_agent import tools  # noqa: E402


class ChatBody(BaseModel):
    message: str


class DisruptionBody(BaseModel):
    disruption_type: str
    on_date: str
    detail: str
    location_id: str = ""
    cast_id: str = ""


@app.get("/healthz")
async def healthz():
    return {"ok": True, "service": "calltime"}


@app.get("/")
async def dashboard():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/api/stripboard")
async def api_stripboard():
    return tools.get_stripboard()


@app.get("/api/disruptions")
async def api_disruptions():
    return tools.list_disruptions()


@app.post("/api/scan")
async def api_scan():
    """Run the Disruption Scout over upcoming days (live Gemini + Parallel)."""
    text = await agent_runner.ask_agent(
        "Scan the next three scheduled shoot days for real-world problems "
        "(weather on exteriors, closures, local events). Record confirmed "
        "disruptions and summarize what you found and which days are broken."
    )
    return {"agent": text, "disruptions": tools.list_disruptions()}


@app.post("/api/report")
async def api_report(body: DisruptionBody):
    """Manually report a disruption (sick call, location cancellation, ...)."""
    try:
        return tools.report_disruption(
            body.disruption_type,
            body.on_date,
            body.detail,
            location_id=body.location_id,
            cast_id=body.cast_id,
            source="manual",
        )
    except (KeyError, ValueError) as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@app.post("/api/reset")
async def api_reset():
    """Reset demo state: seed schedule restored, disruptions cleared."""
    return tools.reset_state()


@app.get("/api/replan-options")
async def api_replan_options():
    return tools.get_replan_options()


@app.post("/api/apply/{option_id}")
async def api_apply(option_id: int):
    result = tools.apply_replan(option_id)
    status = 400 if "error" in result else 200
    return JSONResponse(result, status_code=status)


@app.get("/api/callsheet/{shoot_date}")
async def api_callsheet(shoot_date: str):
    result = tools.generate_callsheet(shoot_date)
    status = 404 if "error" in result else 200
    return JSONResponse(result, status_code=status)


@app.post("/api/chat")
async def api_chat(body: ChatBody):
    text = await agent_runner.ask_agent(body.message)
    return {"agent": text}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
