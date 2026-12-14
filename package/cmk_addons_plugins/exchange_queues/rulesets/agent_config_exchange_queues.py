#!/usr/bin/env python3
"""Agent Bakery rule for deploying exchange_queues.ps1 (editions with the Agent Bakery)."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    CascadingSingleChoice,
    CascadingSingleChoiceElement,
    DefaultValue,
    DictElement,
    Dictionary,
    FixedValue,
    TimeMagnitude,
    TimeSpan,
    validators,
)
from cmk.rulesets.v1.rule_specs import AgentConfig, Topic


def _deploy_options() -> Dictionary:
    return Dictionary(
        elements={
            "interval": DictElement(
                required=True,
                parameter_form=TimeSpan(
                    title=Title("Run interval (cache age)"),
                    help_text=Help(
                        "How often the plug-in runs. The agent returns the cached result "
                        "between runs. Minimum 60 seconds."
                    ),
                    displayed_magnitudes=(TimeMagnitude.MINUTE, TimeMagnitude.SECOND),
                    prefill=DefaultValue(120.0),
                    custom_validate=(validators.NumberInRange(min_value=60.0),),
                ),
            ),
            "timeout": DictElement(
                required=True,
                parameter_form=TimeSpan(
                    title=Title("Timeout"),
                    help_text=Help("Maximum time the plug-in may run before the agent stops it."),
                    displayed_magnitudes=(TimeMagnitude.MINUTE, TimeMagnitude.SECOND),
                    prefill=DefaultValue(90.0),
                    custom_validate=(validators.NumberInRange(min_value=10.0),),
                ),
            ),
        },
    )


def _parameter_form() -> Dictionary:
    return Dictionary(
        help_text=Help(
            "Deploys the Windows agent plug-in <tt>exchange_queues.ps1</tt>, which reports "
            "Exchange transport queues using <tt>Get-Queue</tt>. Assign this rule to your "
            "Exchange Mailbox and Edge Transport servers. The plug-in always runs "
            "asynchronously, because loading the Exchange management snap-in takes several "
            "seconds."
        ),
        elements={
            "deployment": DictElement(
                required=True,
                parameter_form=CascadingSingleChoice(
                    title=Title("Deployment"),
                    elements=(
                        CascadingSingleChoiceElement(
                            name="deploy",
                            title=Title("Deploy the Exchange queues plug-in"),
                            parameter_form=_deploy_options(),
                        ),
                        CascadingSingleChoiceElement(
                            name="do_not_deploy",
                            title=Title("Do not deploy the Exchange queues plug-in"),
                            parameter_form=FixedValue(value=None),
                        ),
                    ),
                    prefill=DefaultValue("deploy"),
                ),
            ),
        },
    )


rule_spec_exchange_queues_bakery = AgentConfig(
    name="exchange_queues",
    title=Title("MS Exchange queues (Windows, PowerShell Get-Queue)"),
    topic=Topic.APPLICATIONS,
    parameter_form=_parameter_form,
)
