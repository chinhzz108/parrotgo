"""Versioned, strict input/output contracts; no application imports."""
from pathlib import Path
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Check(Strict):
    path: str
    op: Literal['eq', 'ne', 'contains', 'folded_contains', 'not_contains', 'regex', 'unchanged', 'changed', 'truthy', 'falsy', 'in']
    value: Any = None
    reason: str

    @model_validator(mode='after')
    def non_vacuous(self):
        if self.op in {'contains','folded_contains','not_contains','regex'}:
            if not isinstance(self.value,str) or not self.value:
                raise ValueError('Text checks require a nonempty string value')
        if self.op=='in' and (not isinstance(self.value,list) or not self.value):
            raise ValueError('Membership checks require a nonempty list')
        if self.op=='regex':
            import re
            try: re.compile(self.value)
            except re.error as exc: raise ValueError('Invalid regex') from exc
        return self


class Event(Strict):
    kind: Literal['say', 'timeout', 'advance', 'answer', 'prepare', 'invalidate', 'commit',
                  'fault', 'new_session', 'resume', 'race', 'delivery', 'segments', 'terminal_probe'] = 'say'
    text: str = ''
    information: Literal['clear', 'ambiguous', 'irrecoverable'] = 'clear'
    seconds: float = Field(default=0, ge=0)
    checks: list[Check] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)


class Scenario(Strict):
    schema_version: Literal[1] = 1
    id: str = Field(pattern=r'^[A-Za-z0-9_-]{1,100}$')
    family: str
    title: str
    severity: Literal['critical', 'high', 'normal'] = 'high'
    scope: Literal['conversation', 'component'] = 'conversation'
    context: str
    events: list[Event] = Field(min_length=1, max_length=100)
    tags: list[str] = Field(default_factory=list)
    source: str = 'synthetic'
    parent: str | None = None
    mutation: dict[str, Any] | None = None

    @model_validator(mode='after')
    def oracle_required(self):
        if not any(e.checks for e in self.events):
            raise ValueError('At least one explicit behavioral oracle is required')
        return self


class RunConfig(Strict):
    nlu_engine: Literal['legacy', 'model_v2'] = 'legacy'
    model_fixtures: bool = False
    profile: Literal['smoke', 'regression', 'stress', 'live'] = 'regression'
    mode: Literal['offline', 'live', 'replay'] = 'offline'
    addressbridge: Literal['off', 'shadow', 'on'] = 'on'
    output: Path = Path('reports/robustness')
    scratch: Path = Path('.tmp/robustness')
    run_id: str | None = Field(default=None, pattern=r'^[A-Za-z0-9_-]{1,100}$')
    max_cases: int | None = Field(default=None, gt=0)
    max_turns: int = Field(default=15, ge=1, le=100)
    max_requests: int = Field(default=1000, ge=0, le=1000)
    max_seconds: float = Field(default=1800, gt=0)
    start_time: str = '2026-10-16T10:00:00+07:00'
    shard: int = Field(default=0, ge=0)
    shards: int = Field(default=1, ge=1)
    resume: bool = False
    cassette: Path | None = None
    judge: bool = False
    storage: Literal['disk','memory'] = 'disk'
    corpus_fingerprint: str | None = None

    @model_validator(mode='after')
    def valid_run(self):
        if self.shard >= self.shards:
            raise ValueError('shard must be less than shards')
        if self.mode == 'live' and (self.max_cases is None or self.max_cases > 50):
            self.max_cases = 50
        if self.mode == 'live' and self.max_turns > 15:
            raise ValueError('Live limit is 15 turns per case')
        if self.mode == 'live' and self.max_seconds > 1800:
            raise ValueError('Live limit is 1800 seconds')
        if self.resume and not self.run_id:
            raise ValueError('resume requires run_id')
        if self.mode == 'replay' and not self.cassette:
            raise ValueError('replay requires an exact-request cassette')
        if self.judge and self.mode != 'live':
            raise ValueError('Judge requires explicit live mode')
        return self
