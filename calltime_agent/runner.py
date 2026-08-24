"""Programmatic entry to the agent network for the dashboard API.

One persistent dashboard session so the coordinator keeps context across
scan -> replan -> approve. InMemoryRunner is fine for the single-user demo;
swap the session service for a database-backed one when multi-user matters.
"""

from __future__ import annotations

from google.adk.runners import InMemoryRunner
from google.genai import types

from .agent import root_agent

APP_NAME = "calltime"
USER_ID = "first-ad"

_runner: InMemoryRunner | None = None


def _get_runner() -> InMemoryRunner:
    global _runner
    if _runner is None:
        _runner = InMemoryRunner(agent=root_agent, app_name=APP_NAME)
    return _runner


async def ask_agent(message: str, session_id: str = "dashboard") -> str:
    """Send one message through the coordinator; return the final text."""
    runner = _get_runner()
    ss = runner.session_service
    session = await ss.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )
    if session is None:
        await ss.create_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=session_id
        )

    final = ""
    content = types.Content(role="user", parts=[types.Part(text=message)])
    async for event in runner.run_async(
        user_id=USER_ID, session_id=session_id, new_message=content
    ):
        if event.is_final_response() and event.content and event.content.parts:
            text = event.content.parts[0].text
            if text:
                final = text
    return final
