#!/usr/bin/env python3
"""MS Exchange transport queues via PowerShell Get-Queue.

Agent section produced by the Windows agent plugin exchange_queues.ps1:

<<<exchange_queues:sep(124)>>>
STATUS|OK|EXCH01
QUEUE|EXCH01\\Submission|Undefined|Ready|0||
QUEUE|EXCH01\\12|SmartHostConnectorDelivery|Retry|14|contoso.mail.protection.outlook.com|451 4.4.0 ...

One service per queue group: Submission, Delivery (all next-hop delivery
queues summed), Unreachable, Poison and, if present, Shadow.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from cmk.agent_based.v2 import (
    AgentSection,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Result,
    Service,
    State,
    StringTable,
    check_levels,
)

ALWAYS_DISCOVER = ("Submission", "Delivery", "Unreachable", "Poison")

# Per-group defaults, used when no rule sets "levels" for the service.
DEFAULT_LEVELS: Mapping[str, tuple[str, Any]] = {
    "Submission": ("fixed", (100, 250)),
    "Delivery": ("fixed", (250, 500)),
    "Unreachable": ("fixed", (10, 50)),
    "Poison": ("fixed", (1, 5)),
    "Shadow": ("no_levels", None),
}

SPECIAL_QUEUES = ("Submission", "Unreachable", "Poison")


@dataclass(frozen=True)
class Queue:
    identity: str
    delivery_type: str
    status: str
    messages: int
    next_hop: str
    last_error: str

    @property
    def group(self) -> str:
        parts = self.identity.split("\\")
        if len(parts) >= 2 and parts[1] in SPECIAL_QUEUES:
            return parts[1]
        if "Shadow" in parts[1:] or self.delivery_type == "ShadowRedundancy":
            return "Shadow"
        return "Delivery"

    @property
    def label(self) -> str:
        return self.next_hop or self.identity


@dataclass
class Section:
    error: str | None = None
    queues: list[Queue] = field(default_factory=list)


def parse_exchange_queues(string_table: StringTable) -> Section | None:
    section = Section()
    seen_status = False
    for line in string_table:
        if not line:
            continue
        if line[0] == "STATUS":
            seen_status = True
            if len(line) < 2 or line[1] != "OK":
                section.error = (len(line) > 2 and "|".join(line[2:])) or "unknown error"
        elif line[0] == "QUEUE" and len(line) >= 7:
            try:
                messages = int(line[4])
            except ValueError:
                continue
            section.queues.append(
                Queue(
                    identity=line[1],
                    delivery_type=line[2],
                    status=line[3],
                    messages=messages,
                    next_hop=line[5],
                    last_error="|".join(line[6:]).strip(),
                )
            )
    return section if seen_status else None


agent_section_exchange_queues = AgentSection(
    name="exchange_queues",
    parse_function=parse_exchange_queues,
)


def discover_exchange_queues(section: Section) -> DiscoveryResult:
    for group in ALWAYS_DISCOVER:
        yield Service(item=group)
    if any(q.group == "Shadow" for q in section.queues):
        yield Service(item="Shadow")


def check_exchange_queues(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    if section.error:
        yield Result(state=State.CRIT, summary=f"Get-Queue failed: {section.error}")
        return

    queues = sorted(
        (q for q in section.queues if q.group == item),
        key=lambda q: q.messages,
        reverse=True,
    )
    total = sum(q.messages for q in queues)

    yield from check_levels(
        total,
        levels_upper=params.get("levels", DEFAULT_LEVELS.get(item, ("no_levels", None))),
        metric_name="exchange_queue_messages",
        render_func=lambda v: f"{int(v)}",
        label="Messages",
    )

    if item in ("Delivery", "Shadow"):
        yield Result(state=State.OK, summary=f"Queues: {len(queues)}")

    retry_state = State(params.get("retry_state", State.WARN.value))
    suspended_state = State(params.get("suspended_state", State.WARN.value))

    for q in queues:
        if q.status == "Retry":
            yield Result(
                state=retry_state,
                summary=f"{q.label}: Retry ({q.messages} msg)",
                details=f"{q.label} ({q.delivery_type}): Retry, {q.messages} messages, "
                f"last error: {q.last_error or 'none'}",
            )
        elif q.status == "Suspended":
            yield Result(
                state=suspended_state,
                summary=f"{q.label}: Suspended ({q.messages} msg)",
            )
        elif q.messages:
            yield Result(
                state=State.OK,
                notice=f"{q.label} ({q.delivery_type}): {q.status}, {q.messages} messages",
            )


check_plugin_exchange_queues = CheckPlugin(
    name="exchange_queues",
    service_name="Exchange Queue %s",
    discovery_function=discover_exchange_queues,
    check_function=check_exchange_queues,
    check_default_parameters={},
    check_ruleset_name="exchange_queues_ps",
)
