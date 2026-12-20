"""Pick the part of the SITUATION report that matches what the player said.

The report is a list of lines, each starting with a label such as "TIME:" or
"ENEMY:". Only a few lines are always sent (YOU, NAME, MARKED and PLAYER
INVENTORY). Other lines are sent when the
player's words match that label's trigger list, or in full when the player
asks for a full report.
"""

from __future__ import annotations

import re

ROLE_SOLDIER = "soldier"
ROLE_CIVILIAN = "civilian"

CORE_LABEL = "YOU"
# Always sent: who the NPC is, the thing the player marked and what the player is carrying.
ALWAYS_LABELS = frozenset({CORE_LABEL, "NAME", "MARKED", "PLAYER INVENTORY"})
FULL_PHRASES = ("full report", "sitrep", "everything")

TRIGGERS: dict[str, frozenset[str]] = {
    "TIME": frozenset({"time", "date", "hour", "clock", "weather", "rain", "fog", "wind", "sunset", "night", "day"}),
    "POSITION": frozenset({"where", "grid", "position", "road", "cover", "direction", "altitude", "height"}),
    "HIGH GROUND": frozenset({"high", "hill", "ridge", "height", "elevated"}),
    "ORDERS": frozenset({"order", "orders", "move", "waypoint"}),
    "TEAM": frozenset({"colour", "color", "team", "assigned", "assign", "red", "green", "blue", "yellow", "white"}),
    "ENEMY": frozenset(
        {"see", "spot", "spotted", "enemy", "enemies", "hostile", "contact", "anyone", "shoot", "threat", "around", "nearby",
         "mark", "marker", "map"}
    ),
    "SQUAD": frozenset({"squad", "team", "group", "guys", "men", "alone", "friendly", "others"}),
    "WEAPONS": frozenset({"ammo", "ammunition", "mag", "mags", "magazine", "rounds", "gun", "rifle", "weapon", "primary"}),
    "INVENTORY": frozenset({"inventory", "gear", "carry", "carrying", "supplies", "medic", "frag", "grenade", "grenades"}),
    "CIVILIANS": frozenset(
        {"civilian", "civilians", "civvie", "civvies", "local", "locals", "villager", "villagers", "people", "mark", "marker", "map"}
    ),
    "VEHICLE": frozenset({"vehicle", "truck", "tank", "chopper", "heli", "car", "ride", "mark", "marker", "map"}),
    "PLAYER": frozenset(
        {"hurt", "health", "injured", "wounded", "stance", "status", "ok", "okay", "alive", "bleeding", "grid", "coordinates", "coords"}
    ),
}

_WORD = re.compile(r"[a-z']+")
_ROLE_GEAR = frozenset({"rifle", "carbine", "smg", "lmg", "frag", "grenade", "smoke"})


def _label(line: str) -> str:
    head, sep, _ = line.partition(":")
    return head.strip() if sep else ""


def _lines(report: str) -> list[str]:
    return [line for line in report.splitlines() if line.strip()]


def select_context(report: str, player_text: str, always: frozenset[str] = frozenset()) -> str:
    """Return the report lines that answer what the player said.

    `always` adds labels to the picked lines whatever the words (team talk adds SQUAD).
    Returns "" when the report has no YOU line (the caller sends "unknown").
    """
    lines = _lines(report)
    core = [line for line in lines if _label(line) == CORE_LABEL]
    if not core:
        return ""

    text = " ".join(player_text.lower().split())
    if any(phrase in text for phrase in FULL_PHRASES):
        return "\n".join(lines)

    words = set(_WORD.findall(text))
    wanted = {label for label, triggers in TRIGGERS.items() if words & triggers} | set(always)
    picked = [line for line in lines if _label(line) in ALWAYS_LABELS or _label(line) in wanted]
    return "\n".join(picked)


def role_from_context(report: str) -> str:
    """Soldier if the NPC holds a weapon or carries combat gear, otherwise civilian."""
    for line in _lines(report):
        label = _label(line)
        if label not in ("WEAPONS", "INVENTORY"):
            continue
        lowered = line.lower()
        if label == "WEAPONS" and "holding nothing" not in lowered:
            return ROLE_SOLDIER
        if set(_WORD.findall(lowered)) & _ROLE_GEAR:
            return ROLE_SOLDIER
    return ROLE_CIVILIAN
