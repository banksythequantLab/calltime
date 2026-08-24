"""Domain models for CallTime.

Everything here is deterministic, plain-Python, and AI-free by design:
Gemini agents *propose*, this layer *validates*. Keep it that way — it is
what makes the replans trustworthy enough to demo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import Enum
from typing import Optional


class IntExt(str, Enum):
    INT = "INT"
    EXT = "EXT"


class DayNight(str, Enum):
    DAY = "DAY"
    NIGHT = "NIGHT"


class DisruptionType(str, Enum):
    WEATHER = "WEATHER"
    CAST = "CAST"
    LOCATION = "LOCATION"


@dataclass(frozen=True)
class Scene:
    """One strip on the stripboard."""

    id: str                      # scene number, e.g. "12A"
    slug: str                    # "EXT. HARBOR DOCK - DAY"
    int_ext: IntExt
    day_night: DayNight
    location_id: str
    cast_ids: tuple[str, ...]
    pages_eighths: int           # script length in eighths of a page
    est_hours: float             # estimated shooting hours

    @property
    def pages(self) -> str:
        whole, eighth = divmod(self.pages_eighths, 8)
        if whole and eighth:
            return f"{whole} {eighth}/8"
        if whole:
            return str(whole)
        return f"{eighth}/8"


@dataclass(frozen=True)
class CastMember:
    id: str                      # cast number as string, "1" = lead
    name: str                    # fictional
    role: str
    unavailable: tuple[date, ...] = ()


@dataclass(frozen=True)
class Location:
    id: str
    name: str
    address: str                 # used by the Disruption Scout's web lookups
    available_from: date
    available_to: date
    weather_exposed: bool = True   # matters only for EXT scenes


@dataclass(frozen=True)
class CrewMember:
    id: str
    name: str
    department: str


@dataclass
class ShootDay:
    """One production day: a date, its scenes, and its call."""

    date: date
    scene_ids: list[str]
    general_call: time = time(7, 0)

    def copy(self) -> "ShootDay":
        return ShootDay(self.date, list(self.scene_ids), self.general_call)


@dataclass(frozen=True)
class DisruptionEvent:
    """Structured output of the Disruption Scout."""

    type: DisruptionType
    on_date: date
    detail: str
    location_id: Optional[str] = None
    cast_id: Optional[str] = None
    source: str = "manual"       # "parallel-search" when found by the Scout
    confidence: float = 1.0


@dataclass
class Production:
    title: str
    days: list[ShootDay]
    scenes: dict[str, Scene]
    cast: dict[str, CastMember]
    locations: dict[str, Location]
    crew: list[CrewMember]
    # hours to company-move between two different locations (flat estimate)
    company_move_hours: float = 1.0

    def day_for(self, d: date) -> Optional[ShootDay]:
        for sd in self.days:
            if sd.date == d:
                return sd
        return None

    def scenes_for(self, sd: ShootDay) -> list[Scene]:
        return [self.scenes[sid] for sid in sd.scene_ids]

    def day_length_hours(self, sd: ShootDay) -> float:
        """Estimated shooting hours incl. company moves between locations."""
        scenes = self.scenes_for(sd)
        if not scenes:
            return 0.0
        hours = sum(s.est_hours for s in scenes)
        locs = {s.location_id for s in scenes}
        moves = max(0, len(locs) - 1)
        return hours + moves * self.company_move_hours

    def wrap_estimate(self, sd: ShootDay) -> datetime:
        start = datetime.combine(sd.date, sd.general_call)
        return start + timedelta(hours=self.day_length_hours(sd))
