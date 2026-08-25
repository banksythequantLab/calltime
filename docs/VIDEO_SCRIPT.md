# CallTime — 3-Minute Demo Video Script

Target: 2:50 runtime. Screen recording of the dashboard at 1440×900, voiceover.
Rehearse the whole loop twice before recording. English, no music over VO.

## 0:00–0:20 — The problem (over dashboard, static)

> "A day of physical production costs one hundred to three hundred thousand
> dollars. When weather, a sick actor, or a lost location breaks the schedule,
> the first AD rebuilds it by hand — stripboard, cast day-out-of-days,
> turnaround rules, call sheets, and a phone call to every department.
> Hours of work, under pressure. This is CallTime: an agentic first AD."

Screen: the Harbor Run stripboard, clean, no disruptions.

## 0:20–1:00 — Live sensing (the Parallel moment)

Action: click **Scan next 3 days**. While agents run, narrate:

> "CallTime's Disruption Scout is a Gemini agent that watches the real world.
> Right now it's calling Parallel's Search API live — pulling weather
> forecasts, road closures, and local news for every location on the next
> three shoot days."

When the report lands, scroll the Agent Report panel:

> "It found real conditions — and it exercises judgment. It doesn't invent
> problems; it records a disruption only when the evidence is concrete."

## 1:00–1:20 — The day breaks

Action: use **Report a disruption** — WEATHER, the dock day's date, L1,
"NWS: 90% rain, 30mph gusts at Pier 9". (Sick calls come by phone, not web
search — manual reporting is part of the product.)

> "A storm just killed Tuesday's exterior dock day. Watch."

Screen: Sep 8 flags red, disruption appears in the feed.

## 1:20–2:00 — Validated replanning (the trust moment)

Screen: replan options panel.

> "The Schedule Optimizer proposes three replans — and here's the part that
> matters: Gemini proposes, deterministic code disposes. Every option you
> see has already passed a constraint checker — cast availability, location
> windows, ten-hour turnaround, weather exposure. The model cannot show the
> AD an invalid schedule."

Action: click **Apply this replan** on option 1 (Swap Sep 08 with Sep 07).
Screen: strips visibly swap between the two day columns.

> "The AD stays in command — nothing applies without approval. One click,
> and the stripboard re-solves."

## 2:00–2:30 — The cascade

Action: click the new Sep 8 day header → call sheet modal.

> "The call sheet regenerates from the approved schedule — scenes, cast
> calls, locations, estimated wrap."

Close modal; show Agent Report panel with change notices:

> "And per-department change notices are drafted for review. What took the
> production office an afternoon took CallTime about a minute."

## 2:30–2:50 — Close

Screen: architecture beat — README diagram or dashboard wide shot.

> "CallTime is a four-agent Gemini network on Google's Agent Development
> Kit, with Parallel's Search API as its sensing layer, deployed on Cloud
> Run. Today's tools plan the schedule. CallTime is the first that re-plans
> it when the world changes."

End card: **CallTime — the agentic 1st AD.** Repo URL + hosted URL.

## Recording checklist

- [ ] Restart the server first (resets demo state)
- [ ] Browser at 100% zoom, 1440×900, no bookmarks bar
- [ ] Run the scan once before recording so its latency is known
- [ ] Do NOT show .env, keys, or the terminal
- [ ] Upload public to YouTube, title "CallTime — Agentic Cinema Hackathon Demo"
- [ ] Confirm <= 3:00 — judges stop watching at 3:00 sharp
