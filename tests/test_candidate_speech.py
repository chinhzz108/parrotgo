import pytest

from src.services.templates import render_template_by_action


@pytest.mark.parametrize('target', ['pickup', 'destination', 'stopovers:0'])
@pytest.mark.parametrize('count', [1, 2, 5])
def test_only_first_candidate_is_spoken(target, count):
    slot = {'candidates': [{'formatted': f'Hospital {i}, Ward {i}, City {i}'} for i in range(count)]}
    slots = {'stopovers': [{'address': slot}]} if target.startswith('stopovers:') else {target: slot}
    text = render_template_by_action(
        {'action_type': 'clarify_address', 'target_slots': [target], 'metadata': {'type': 'ab'}}, slots,
    )
    assert 'Hospital 0, Ward 0, City 0' in text
    assert 'Hospital 1' not in text
    assert 'không ạ?' in text
