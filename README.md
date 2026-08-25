# CallTime

**An agentic 1st AD that replans the shooting day.**

When weather, cast availability, or a location breaks a production day, CallTime's
Gemini agent network detects it from the live web, re-solves the stripboard against
real scheduling constraints, regenerates the call sheet, and drafts crew
notifications — with the human 1st AD approving every change.

Built for the **Agentic Cinema** hackathon — **Parallel track**.

## Why this matters

A day of physical production costs $100k–$300k. When the schedule breaks, the 1st AD
and production coordinator re-cascade everything by hand: re-order strips against cast
day-out-of-days, turnaround rules, and location windows; re-issue the call sheet; call
every department. Hours of work under pressure, and mistakes cost meal penalties,
forced calls, and lost days.

## Architecture

```
                      calltime_coordinator (Gemini, ADK)
        ┌──────────────┬─────────────────┬──────────────────┐
 disruption_scout  schedule_optimizer  callsheet_generator  comms_drafter
   (Gemini)            (Gemini)            (Gemini)           (Gemini)
      │                    │                   │
 Parallel Search      deterministic       deterministic
 API (parallel-web,   replanner +         call sheet
 live at runtime)     constraint checker  renderer
```

The design principle: **Gemini proposes, code disposes.** Agents interpret the messy
world (is this forecast a real problem?) and speak production language; every schedule
that reaches the AD has passed a deterministic constraint checker
(`calltime_core/constraints.py`) — cast availability, location windows, weather
exposure, 10-hour turnaround, overtime flags. The model never invents an unvalidated
schedule.

## Partner integration (Parallel)

`calltime_tools/parallel_search.py` calls Parallel's Search API **at runtime** via the
official `parallel-web` SDK. The Disruption Scout uses it to check weather, road
closures, local events, and sun times for each location and shoot date, then records
structured disruption events with source citations.

## Google Cloud

- **Gemini** via **Google ADK** (`google-adk`) — all four agents; no other AI models
  or APIs are used anywhere in the project (contest rule, and checked in code review).
- **Cloud Run** — deployment target (`main.py` + `Dockerfile`).

## Repo layout

```
calltime_agent/     ADK agent package (root_agent + tool bridge)
calltime_core/      Deterministic, AI-free domain: models, constraints,
                    replanner, call sheet renderer, store
calltime_tools/     Parallel Search API tools (runtime partner integration)
data/               Seed data: "Harbor Run", a fictional production
tests/              Constraint + replanner tests
main.py             FastAPI entry point (Cloud Run)
```

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env        # add your keys

# tests (no keys needed)
python -m pytest tests/ -q

# dev UI
adk web                     # then pick calltime_agent

# server (what Cloud Run runs)
python main.py              # http://localhost:8080
```

### Environment

| Variable | Purpose |
|---|---|
| `GOOGLE_API_KEY` | Gemini (or use Vertex AI auth) |
| `PARALLEL_API_KEY` | Parallel Search API |
| `CALLTIME_GEMINI_MODEL` | Optional; defaults to `gemini-3.6-flash` |
| `CALLTIME_OFFLINE` | `1` = canned search results for tests/rehearsal |

## Demo scenario

“Rain kills the dock day.” The scout finds a storm hitting Pier 9 on the Sep 8
exterior day, records a WEATHER disruption, the optimizer offers three validated
options (best: swap the dock day with the Sep 7 stage interior day), the AD approves,
call sheets regenerate, and per-department change notices are drafted for review.

## Why this doesn't already exist

Today's tools plan the schedule; none re-plan it when the world changes.
Movie Magic Scheduling is manual stripboard work. StudioBinder, Yamdu, and
SetHero digitized the stripboard and call sheet — SetHero-class tools will
*display* a weather forecast on the call sheet, but nothing acts on it. The
newest AI schedulers (Cinetech, CinePlan, Filmustage) generate a *baseline*
schedule from the script in pre-production. CallTime covers the other, more
expensive half of the problem: sensing live disruptions during production,
producing constraint-validated replans, and cascading the approved change
into call sheets and crew comms. Existing tools plan; CallTime re-plans.

## Roadmap (contest window)

- [x] Stripboard dashboard UI (`web/index.html` served at `/`)
- [ ] Session-scoped state (Firestore) instead of module-level demo state
- [ ] Deploy to Cloud Run + demo video

## Deploy (Cloud Run)

One command once billing is active on project `calltime-hack-2026`:

```bash
gcloud run deploy calltime --source . --project calltime-hack-2026 \
  --region us-east1 --allow-unauthenticated \
  --set-env-vars CALLTIME_GEMINI_MODEL=gemini-3.6-flash \
  --set-secrets GOOGLE_API_KEY=google-api-key:latest,PARALLEL_API_KEY=parallel-api-key:latest
```

## License

MIT — see [LICENSE](LICENSE). *Harbor Run* and all names in the seed data are
fictional, created for this project.
