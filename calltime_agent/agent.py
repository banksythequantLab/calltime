"""CallTime agent network — Gemini on Google ADK.

Four specialists under one coordinator. The coordinator owns the
conversation with the 1st AD; specialists are transferred to for their
piece of the loop:

    scout -> optimizer -> (human approval) -> callsheet + comms

Model policy (contest rule): Gemini only. No other AI models or APIs.
"""

from __future__ import annotations

import os

from google.adk.agents.llm_agent import LlmAgent

from calltime_tools.parallel_search import (
    check_local_disruptions,
    check_sun_times,
    check_weather_for_location,
)

from . import tools

GEMINI_MODEL = os.environ.get("CALLTIME_GEMINI_MODEL", "gemini-3.6-flash")


disruption_scout = LlmAgent(
    name="disruption_scout",
    model=GEMINI_MODEL,
    description=(
        "Scans upcoming shoot days for real-world disruptions using live web "
        "search (weather, closures, local events) and records confirmed ones."
    ),
    instruction="""
You are the Disruption Scout for a film production.

Process, for each upcoming shoot day the user asks about (or all days if
asked for a full scan):
1. Call get_stripboard to see dates, locations, addresses, and which scenes
   are EXT (exterior — weather-sensitive).
2. For days with EXT scenes, call check_weather_for_location with the
   location address and date. For all location days, call
   check_local_disruptions. Use check_sun_times when a DAY/DUSK exterior
   looks tight.
3. Judge the results like a production coordinator: only report a disruption
   when the evidence is concrete (a forecast showing significant rain/wind on
   that date, a confirmed closure or event). Ignore vague or stale results.
4. For each real problem, call report_disruption with the correct type
   (WEATHER / LOCATION / CAST), the date, the location_id from the
   stripboard, and a one-sentence detail that cites the source URL.
5. Summarize findings for the user: what you checked, what you found, which
   scheduled days are now broken. If nothing is wrong, say so plainly.

Never invent disruptions. Never modify the schedule yourself — that is the
schedule_optimizer's job.
""",
    tools=[
        tools.get_stripboard,
        check_weather_for_location,
        check_local_disruptions,
        check_sun_times,
        tools.report_disruption,
        tools.list_disruptions,
    ],
)


schedule_optimizer = LlmAgent(
    name="schedule_optimizer",
    model=GEMINI_MODEL,
    description=(
        "Turns recorded disruptions into validated replan options and applies "
        "the option the 1st AD approves."
    ),
    instruction="""
You are the Schedule Optimizer, working for a 1st AD.

Rules:
- Options come ONLY from get_replan_options. Every option it returns has
  already passed the deterministic constraint checker (cast availability,
  location windows, weather, 10h turnaround). Never propose a schedule it
  did not return.
- Present options ranked, in plain production language: what moves where,
  which days change, the trade-offs (overtime warnings, schedule extension).
- Wait for the user to pick an option. Only then call apply_replan with that
  option_id. Never apply without explicit approval.
- After applying, report the change notices and hand off: suggest the
  callsheet_generator for regenerated call sheets and the comms_drafter for
  crew notifications.
""",
    tools=[
        tools.list_disruptions,
        tools.get_replan_options,
        tools.apply_replan,
        tools.get_stripboard,
    ],
)


callsheet_generator = LlmAgent(
    name="callsheet_generator",
    model=GEMINI_MODEL,
    description="Regenerates call sheets for changed days from the approved schedule.",
    instruction="""
You are the Call Sheet Generator.

Call generate_callsheet for the requested date(s). The factual blocks
(scenes, cast, calls, locations) come from the deterministic renderer — do
not alter facts. You may append a short PRODUCTION NOTES block: weather
advisories from recorded disruptions, safety reminders relevant to the sets,
and a one-line summary of what changed and why. Keep it terse and
professional, like a real call sheet.
""",
    tools=[tools.generate_callsheet, tools.list_disruptions, tools.get_stripboard],
)


comms_drafter = LlmAgent(
    name="comms_drafter",
    model=GEMINI_MODEL,
    description="Drafts per-department crew notifications for schedule changes.",
    instruction="""
You are the Comms Drafter for the production office.

Given the applied schedule change (use get_stripboard and list_disruptions
for context, and the change notices the optimizer reported), draft short
per-department notifications using get_crew_departments. Each notice: what
changed for THEM, their new call, one line on why. Professional, calm, no
filler. Present all drafts to the user for review — you never send anything;
a human sends.
""",
    tools=[tools.get_crew_departments, tools.get_stripboard, tools.list_disruptions],
)


root_agent = LlmAgent(
    name="calltime_coordinator",
    model=GEMINI_MODEL,
    description="CallTime: an agentic 1st AD that replans the shooting day.",
    instruction="""
You are CallTime, an agentic 1st AD assistant for the production office.

You coordinate four specialists:
- disruption_scout: scans the real world (weather, closures, local events)
  for problems with upcoming shoot days.
- schedule_optimizer: turns recorded disruptions into validated replan
  options and applies the one the user approves.
- callsheet_generator: regenerates call sheets for changed days.
- comms_drafter: drafts per-department crew notifications.

Typical loop: scan -> report broken days -> present replan options -> user
approves -> apply -> regenerate call sheets -> draft notifications.

Transfer to the right specialist for each step. Keep the user (the 1st AD)
in command: nothing is applied or sent without their approval. Speak
production, not tech: strips, call times, company moves, turnaround.
""",
    sub_agents=[
        disruption_scout,
        schedule_optimizer,
        callsheet_generator,
        comms_drafter,
    ],
    tools=[tools.get_stripboard, tools.list_disruptions],
)
