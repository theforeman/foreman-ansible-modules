from plugins.module_utils.foreman_helper import (
    _ensure_host_cv_lce_pair,
    _flatten_entity,
    _hoist_host_content_facet,
    _hostgroup_defines_partial_cve,
)


CURRENT = {
    'content_view_id': 1,
    'lifecycle_environment_id': 2,
}

DESIRED_PAIR = {
    'content_view_id': 1,
    'lifecycle_environment_id': 2,
    'content_source_id': 5,
}


def test_content_source_keeps_playbook_cv_lce_pair():
    payload = {'content_source_id': 5}
    _ensure_host_cv_lce_pair(payload, DESIRED_PAIR, CURRENT)
    assert payload == {
        'content_source_id': 5,
        'content_view_id': 1,
        'lifecycle_environment_id': 2,
    }


def test_content_source_alone_does_not_pin_current_environment():
    payload = {'content_source_id': 5}
    _ensure_host_cv_lce_pair(payload, {'content_source_id': 5}, CURRENT)
    assert payload == {'content_source_id': 5}


def test_one_sided_content_view_borrows_current_lifecycle_environment():
    payload = {'content_view_id': 9}
    _ensure_host_cv_lce_pair(payload, {'content_view_id': 9}, CURRENT)
    assert payload['lifecycle_environment_id'] == 2
    assert payload['content_view_id'] == 9


def test_one_sided_lifecycle_environment_borrows_current_content_view():
    payload = {'lifecycle_environment_id': 8}
    _ensure_host_cv_lce_pair(payload, {'lifecycle_environment_id': 8}, CURRENT)
    assert payload['content_view_id'] == 1


def test_existing_pair_is_left_unchanged():
    payload = {'content_view_id': 9, 'lifecycle_environment_id': 8, 'content_source_id': 5}
    _ensure_host_cv_lce_pair(payload, DESIRED_PAIR, CURRENT)
    assert payload['content_view_id'] == 9
    assert payload['lifecycle_environment_id'] == 8


def test_unrelated_update_is_not_rewritten():
    payload = {'comment': 'note'}
    _ensure_host_cv_lce_pair(payload, DESIRED_PAIR, CURRENT)
    assert payload == {'comment': 'note'}


def test_hostgroup_with_explicit_pair_sends_both_ids():
    payload = {'hostgroup_id': 28}
    _ensure_host_cv_lce_pair(payload, DESIRED_PAIR, CURRENT)
    assert payload == {
        'hostgroup_id': 28,
        'content_view_id': 1,
        'lifecycle_environment_id': 2,
    }


def test_partial_hostgroup_uses_current_environment():
    payload = {'hostgroup_id': 28, 'content_source_id': 5}
    hostgroup = {'content_view_id': None, 'lifecycle_environment_id': 2, 'lifecycle_environment_name': 'Library'}
    _ensure_host_cv_lce_pair(payload, {'content_source_id': 5}, CURRENT, hostgroup=hostgroup)
    assert payload['content_view_id'] == 1
    assert payload['lifecycle_environment_id'] == 2


def test_complete_hostgroup_keeps_inheritance():
    payload = {'hostgroup_id': 28}
    hostgroup = {'content_view_id': 4, 'lifecycle_environment_id': 3, 'content_view_name': 'RHEL9-CV'}
    _ensure_host_cv_lce_pair(payload, {}, CURRENT, hostgroup=hostgroup)
    assert payload == {'hostgroup_id': 28}


def test_content_view_environments_suppress_legacy_ids():
    payload = {'content_view_environment_ids': [11], 'content_source_id': 5}
    _ensure_host_cv_lce_pair(payload, DESIRED_PAIR, CURRENT)
    assert 'content_view_id' not in payload
    assert 'lifecycle_environment_id' not in payload


def test_ids_come_from_nested_content_facet_when_flat_fields_are_missing():
    payload = {'hostgroup_id': 28}
    current_entity = {
        'content_facet_attributes': {
            'content_view_environments': [{
                'content_view': {'id': 6},
                'lifecycle_environment': {'id': 7},
            }],
        },
    }
    hostgroup = {'lifecycle_environment_id': 1}
    _ensure_host_cv_lce_pair(payload, {}, {}, current_entity, hostgroup)
    assert payload['content_view_id'] == 6
    assert payload['lifecycle_environment_id'] == 7


def test_partial_hostgroup_detection():
    assert _hostgroup_defines_partial_cve({'lifecycle_environment_id': 1})
    assert _hostgroup_defines_partial_cve({'content_view_name': 'RHEL9-CV'})
    assert not _hostgroup_defines_partial_cve({'content_view_id': 4, 'lifecycle_environment_id': 1})
    assert not _hostgroup_defines_partial_cve({})
    assert not _hostgroup_defines_partial_cve(None)


def test_hoist_exposes_nested_content_source_for_the_diff():
    entity = {
        'content_view': {'id': 1, 'name': 'Default Organization View'},
        'lifecycle_environment': {'id': 1, 'name': 'Library'},
        'content_facet_attributes': {
            'content_source': {'id': 1, 'name': 'satellite.example.com'},
            'content_source_id': 1,
        },
    }
    spec = {
        'content_view': {'type': 'entity', 'flat_name': 'content_view_id'},
        'lifecycle_environment': {'type': 'entity', 'flat_name': 'lifecycle_environment_id'},
        'content_source': {'type': 'entity', 'flat_name': 'content_source_id'},
    }
    before = _flatten_entity(entity, spec)
    assert 'content_source_id' not in before

    _hoist_host_content_facet(entity)
    after = _flatten_entity(entity, spec)
    assert after['content_source_id'] == 1
    assert after['content_view_id'] == 1
    assert after['lifecycle_environment_id'] == 1
    # An already exposed content view is not replaced.
    assert entity['content_view']['name'] == 'Default Organization View'


def test_satellite_619_shape_sends_the_pair_with_content_source():
    """Playbook sets the current CV, LCE and content source, and a new hostgroup.

    Without the pair, Katello returns 422 when that hostgroup defines only a
    lifecycle environment.
    """
    current = {
        'id': 3,
        'content_view': {'id': 1, 'name': 'Default Organization View'},
        'lifecycle_environment': {'id': 1, 'name': 'Library'},
        'content_facet_attributes': {
            'content_source_id': 1,
            'content_source': {'id': 1, 'name': 'satellite.example.com'},
        },
    }
    desired = {
        'content_view': {'id': 1},
        'lifecycle_environment': {'id': 1},
        'content_source': {'id': 1},
        'hostgroup': {'id': 28},
    }
    spec = {
        'content_view': {'type': 'entity', 'flat_name': 'content_view_id'},
        'lifecycle_environment': {'type': 'entity', 'flat_name': 'lifecycle_environment_id'},
        'content_source': {'type': 'entity', 'flat_name': 'content_source_id'},
        'hostgroup': {'type': 'entity', 'flat_name': 'hostgroup_id'},
    }
    _hoist_host_content_facet(current)
    desired_flat = _flatten_entity(desired, spec)
    current_flat = _flatten_entity(current, spec)
    payload = {key: value for key, value in desired_flat.items() if value != current_flat.get(key)}
    assert payload == {'hostgroup_id': 28}

    _ensure_host_cv_lce_pair(payload, desired_flat, current_flat, current)
    assert payload == {
        'hostgroup_id': 28,
        'content_view_id': 1,
        'lifecycle_environment_id': 1,
    }
