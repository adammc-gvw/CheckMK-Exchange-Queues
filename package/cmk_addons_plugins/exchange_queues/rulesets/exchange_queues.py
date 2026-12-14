#!/usr/bin/env python3
"""Rule set for the exchange_queues (PowerShell Get-Queue) check."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    Integer,
    LevelDirection,
    ServiceState,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, HostAndItemCondition, Topic


def _parameter_form() -> Dictionary:
    return Dictionary(
        help_text=Help(
            "Built-in defaults if levels are not set: Submission 100/250, Delivery 250/500, "
            "Unreachable 10/50, Poison 1/5, Shadow none."
        ),
        elements={
            "levels": DictElement(
                parameter_form=SimpleLevels(
                    title=Title("Upper levels for queued messages"),
                    help_text=Help("Total messages across all queues in this group."),
                    form_spec_template=Integer(unit_symbol="messages"),
                    level_direction=LevelDirection.UPPER,
                    prefill_fixed_levels=DefaultValue((250, 500)),
                ),
            ),
            "retry_state": DictElement(
                parameter_form=ServiceState(
                    title=Title("State if a queue is in Retry"),
                    prefill=DefaultValue(ServiceState.WARN),
                ),
            ),
            "suspended_state": DictElement(
                parameter_form=ServiceState(
                    title=Title("State if a queue is Suspended"),
                    prefill=DefaultValue(ServiceState.WARN),
                ),
            ),
        },
    )


rule_spec_exchange_queues_ps = CheckParameters(
    name="exchange_queues_ps",
    title=Title("MS Exchange queues (PowerShell Get-Queue)"),
    topic=Topic.APPLICATIONS,
    parameter_form=_parameter_form,
    condition=HostAndItemCondition(item_title=Title("Queue group")),
)
