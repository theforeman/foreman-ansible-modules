import sys
from unittest.mock import MagicMock, Mock

from ansible.module_utils.basic import AnsibleModule

import pytest

from plugins.module_utils import foreman_helper


sys.modules['ansible_collections.theforeman.foreman.plugins.module_utils.foreman_helper'] = foreman_helper

from plugins.modules import repository_sync  # noqa: E402


@pytest.mark.parametrize(
    ('product', 'repositories', 'resource', 'action', 'params'),
    [
        ({'id': 1}, [], 'products', 'sync', {'id': 1}),
        ({'id': 1}, [{'id': 2}], 'repositories', 'sync', {'id': 2}),
        (
            {'id': 1},
            [{'id': 2}, {'id': 3}],
            'repositories_bulk_actions',
            'sync_repositories',
            {'ids': [2, 3]},
        ),
    ],
)
def test_sync_repositories(product, repositories, resource, action, params):
    module = Mock()
    module.resource_action.return_value = {'id': 'task-id'}

    task = repository_sync._sync_repositories(module, product, repositories)

    module.resource_action.assert_called_once_with(resource, action, params)
    assert task == {'id': 'task-id'}


@pytest.mark.parametrize(
    ('repository', 'expected_names'),
    [
        ('Fedora, updates', ['Fedora, updates']),
        (['Fedora, updates', 'Extras'], ['Fedora, updates', 'Extras']),
        ([], []),
        (None, []),
    ],
)
def test_repository_name_arguments(monkeypatch, repository, expected_names):
    module = MagicMock()

    def create_module(foreman_spec):
        spec = foreman_spec['repository']
        params = {'_ansible_no_log': True}
        if repository is not None:
            params['repository'] = repository
        monkeypatch.setattr(AnsibleModule, '_load_params', lambda instance: setattr(instance, 'params', params.copy()))
        module.foreman_params = AnsibleModule(argument_spec={'repository': spec}).params
        return module

    def lookup_entity(name):
        if name == 'product':
            return {'id': 42}
        assert name == 'repositories'
        assert module.foreman_params[name] == expected_names
        return [{'id': i} for i in range(len(expected_names))]

    module.lookup_entity.side_effect = lookup_entity
    monkeypatch.setattr(repository_sync, 'KatelloAnsibleModule', create_module)

    repository_sync.main()

    if not expected_names:
        module.resource_action.assert_called_once_with('products', 'sync', {'id': 42})
    elif len(expected_names) == 1:
        module.resource_action.assert_called_once_with('repositories', 'sync', {'id': 0})
    else:
        module.resource_action.assert_called_once_with('repositories_bulk_actions', 'sync_repositories', {'ids': [0, 1]})
