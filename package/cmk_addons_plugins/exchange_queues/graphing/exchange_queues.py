#!/usr/bin/env python3
"""Metric definition for the exchange_queues check."""

from cmk.graphing.v1 import Title
from cmk.graphing.v1.metrics import Color, DecimalNotation, Metric, Unit

metric_exchange_queue_messages = Metric(
    name="exchange_queue_messages",
    title=Title("Queued messages"),
    unit=Unit(DecimalNotation("")),
    color=Color.BLUE,
)
