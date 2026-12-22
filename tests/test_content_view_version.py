import sys
from unittest.mock import MagicMock

import pytest

from plugins.module_utils import foreman_helper


sys.modules['ansible_collections.theforeman.foreman.plugins.module_utils.foreman_helper'] = foreman_helper

from plugins.modules import content_view_version  # noqa: E402


@pytest.mark.parametrize('version', [None, '2.0'])
def test_publish_option_does_not_change_absent_target(monkeypatch, version):
    module = MagicMock()
    module.check_mode = True
    module.desired_absent = True
    module.state = 'absent'
    module.foreman_spec = {'id': {'type': 'int'}}
    module._delete_entity.return_value = None
    module.ensure_entity.side_effect = lambda *args, **kwargs: foreman_helper.ForemanAnsibleModule.ensure_entity(module, *args, **kwargs)
    module.foreman_params = {'publish_only_if_needed': True}
    module.lookup_entity.return_value = {'id': 42, 'needs_publish': False, 'latest_version_id': 7}
    scope = {'organization_id': 4}
    module.scope_for.return_value = scope
    target = None
    if version is not None:
        module.foreman_params['version'] = version
        target = {'id': 9}
        module.find_resource.return_value = target
    monkeypatch.setattr(content_view_version, 'KatelloContentViewVersionModule', lambda **kwargs: module)

    content_view_version.main()

    module.show_resource.assert_not_called()
    if version is None:
        module.find_resource.assert_not_called()
        module._delete_entity.assert_not_called()
        assert module.record_before.call_args == module.record_after.call_args
    else:
        module.find_resource.assert_called_once_with('content_view_versions', search='content_view_id=42,version=2.0', failsafe=True)
        module._delete_entity.assert_called_once_with('content_view_versions', target, scope)
    module.set_entity.assert_called_once_with('entity', target)
    module.ensure_entity.assert_called_once_with('content_view_versions', None, target, params=scope)
    module.resource_action.assert_not_called()
