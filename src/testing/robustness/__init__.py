"""Isolated text conversation evaluation. Importing this package never loads the app."""
from .models import Check, Event, Scenario, RunConfig


def run_case(scenario, config):
    from .engine import run_case as execute
    return execute(scenario, config)


def run_suite(scenarios, config):
    from .engine import run_suite as execute
    return execute(scenarios, config)


__all__ = ['Check', 'Event', 'Scenario', 'RunConfig', 'run_case', 'run_suite']
