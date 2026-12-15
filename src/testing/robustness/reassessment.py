"""Pure re-evaluation of recorded assertions; never runs or edits the bot."""
from copy import deepcopy
from .models import Scenario
from .oracle import grade,no_progress_failures,verify_context


VERSION='1.1-source-folding-progress-context'


def reassess(document):
    scenario=Scenario.model_validate(document['scenario'])
    original=document['result']
    result=deepcopy(original)
    result['original_status']=original['status']
    result['original_failure_codes']=sorted({f['code'] for f in original['failures']})
    # Keep original runtime/driver/safety failures, including inner-turn checks
    # of an answer event that contains several actual approvals.
    result['failures']=[f for f in result['failures'] if not f['code'].startswith(('expected:','context:'))
                        and f['code']!='dialogue:repeated_no_progress']
    trace=document['trace']
    for turn in trace:
        if turn.get('error'): continue
        index=turn['event']
        checks=scenario.events[index].checks
        result['failures'] += [{**f,'event':index} for f in grade(checks,turn['before'],turn['after'],scenario.mutation,index)]
    result['failures'] += no_progress_failures(trace)
    reached,error=verify_context(scenario,trace)
    result['context_reached']=reached
    if error: result['failures'].append(error)
    if original['status']=='PASS' and result['failures']: result['status']='FAIL'
    elif original['status']=='FAIL' and not result['failures']:
        if original.get('events_executed')!=original.get('events_planned'):
            raise ValueError('Cannot turn an incompletely executed case into PASS')
        result['status']='PASS'
    result['grading_version']=VERSION
    return result
