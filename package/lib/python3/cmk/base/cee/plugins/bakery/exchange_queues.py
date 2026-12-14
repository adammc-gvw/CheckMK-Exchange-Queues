#!/usr/bin/env python3
"""Agent Bakery plug-in: deploys exchange_queues.ps1 to Windows hosts.

Configured by the agent rule "MS Exchange queues (Windows, PowerShell Get-Queue)"
(AgentConfig "exchange_queues"). Only used by Checkmk editions with the Agent Bakery;
on Checkmk Raw/Community this file is inert and the plug-in is deployed by hand.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .bakery_api.v1 import OS, FileGenerator, Plugin, register

DEFAULT_INTERVAL = 120  # seconds; the Windows agent's cache_age
DEFAULT_TIMEOUT = 90  # seconds
MIN_INTERVAL = 60


def get_exchange_queues_files(conf: Mapping[str, Any]) -> FileGenerator:
    conf = conf or {}
    mode, options = conf.get("deployment", ("deploy", None))
    if mode != "deploy":
        return

    options = options or {}
    interval = max(MIN_INTERVAL, int(options.get("interval", DEFAULT_INTERVAL)))
    timeout = int(options.get("timeout", DEFAULT_TIMEOUT))

    # Source: ~/local/share/check_mk/agents/windows/plugins/exchange_queues.ps1
    # Target: C:\ProgramData\checkmk\agent\plugins\exchange_queues.ps1
    yield Plugin(
        base_os=OS.WINDOWS,
        source=Path("exchange_queues.ps1"),
        interval=interval,
        asynchronous=True,
        timeout=timeout,
    )


register.bakery_plugin(
    name="exchange_queues",
    files_function=get_exchange_queues_files,
)
