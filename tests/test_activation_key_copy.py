import importlib.util
import sys
from contextlib import contextmanager
from unittest.mock import Mock, call

import pytest

from plugins.module_utils import foreman_helper
from .utils import MODULES_PATH


@contextmanager
def noop_context():
    yield


class ModuleExit(Exception):
    pass


@pytest.mark.parametrize('return_sets', [False, True])
def test_existing_copy_reports_only_destination_sets(monkeypatch, return_sets):
    helper = 'ansible_collections.theforeman.foreman.plugins.module_utils.foreman_helper'
    monkeypatch.setitem(sys.modules, helper, foreman_helper)
    spec = importlib.util.spec_from_file_location('activation_key_under_test', str(MODULES_PATH / 'activation_key.py'))
    activation_key = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(activation_key)

    module = Mock()
    module.state = 'copied'
    module.changed = False
    module.foreman_params = {'new_name': 'Destination', 'return_repository_sets': return_sets}
    module.api_connection.return_value = noop_context()
    module.scope_for.return_value = {'organization_id': 4}
    module.lookup_entity.return_value = {'id': 42}
    module.find_resource_by_name.return_value = {'id': 59}
    rows = [{'id': 91, 'enabled': False, 'enabled_content_override': None}]
    module.resource_action.return_value = {'results': rows}
    fetch_sets = activation_key.KatelloActivationKeyModule.fetch_repository_sets
    module.fetch_repository_sets.side_effect = lambda record: fetch_sets(module, record)
    module.repository_sets = None
    module.exit_json.side_effect = ModuleExit
    monkeypatch.setattr(activation_key, 'KatelloActivationKeyModule', Mock(return_value=module))

    with pytest.raises(ModuleExit):
        activation_key.main()
    module.exit_json.assert_called_once_with()
    assert module.changed is False

    if return_sets:
        assert module.resource_action.call_args_list == [
            call(
                'activation_keys', 'product_content',
                params={'id': 59, 'content_access_mode_all': True, 'per_page': activation_key.PER_PAGE},
                ignore_check_mode=True,
            ),
        ]
        assert module.repository_sets == rows
    else:
        module.resource_action.assert_not_called()
        assert module.repository_sets is None
