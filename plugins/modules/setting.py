#!/usr/bin/python
# -*- coding: utf-8 -*-
# (c) 2018 Matthias M Dellweg (ATIX AG)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

from __future__ import absolute_import, division, print_function
__metaclass__ = type


DOCUMENTATION = '''
---
module: setting
version_added: 1.0.0
short_description: Manage Settings
description:
  - Manage Settings
author:
  - "Matthias M Dellweg (@mdellweg) ATIX AG"
options:
  name:
    description:
      - Name of the Setting
    required: true
    type: str
  value:
    description:
      - value to set the Setting to
      - if missing, reset to default
    required: false
    type: raw
notes:
  - To obtain a list of possible settings for your installation, use the M(theforeman.foreman.setting_info) module
    or the C(hammer settings list) command and look for the C(name) attribute.
  - The web interface by default shows the C(full_name) attribute, which can't be used with this module.
  - When resetting a string setting with a null default, some Foreman versions store an empty string instead of null.
  - Check mode simulates the request and cannot determine which value the server would store.
extends_documentation_fragment:
  - theforeman.foreman.foreman
'''

EXAMPLES = '''
- name: "Set a Setting"
  theforeman.foreman.setting:
    username: "admin"
    password: "changeme"
    server_url: "https://foreman.example.com"
    name: "http_proxy"
    value: "http://localhost:8088"

- name: "Reset a Setting"
  theforeman.foreman.setting:
    username: "admin"
    password: "changeme"
    server_url: "https://foreman.example.com"
    name: "http_proxy"
'''

RETURN = '''
foreman_setting:
  description: Created / Updated state of the setting (deprecated)
  returned: success
  type: dict
entity:
  description: Final state of the affected entities grouped by their type.
  returned: success
  type: dict
  contains:
    settings:
      description: List of settings.
      type: list
      elements: dict
'''


from ansible_collections.theforeman.foreman.plugins.module_utils.foreman_helper import ForemanStatelessEntityAnsibleModule, parameter_value_to_str


class ForemanSettingModule(ForemanStatelessEntityAnsibleModule):
    pass


def setting_value_to_str(value, settings_type):
    if value is None:
        return None
    return parameter_value_to_str(value, settings_type)


def main():
    module = ForemanSettingModule(
        foreman_spec=dict(
            name=dict(required=True),
            value=dict(type='raw'),
        ),
    )

    with module.api_connection():
        entity = module.lookup_entity('entity')

        settings_type = entity['settings_type']
        new_value = module.foreman_params.get('value', entity['default'])
        old_value = entity['value']

        if new_value is None:
            if old_value is None:
                module.foreman_params.pop('value', None)
            elif settings_type in ['string', 'text', None]:
                # The API uses an empty string to reset a string setting with a null default.
                module.foreman_params['value'] = ''
            else:
                module.fail_json(msg=(
                    "Setting '{0}' has a null default that cannot be restored through the Foreman API. "
                    "Set an explicit value instead."
                ).format(entity['name']))
        # Allow to pass integers as string
        else:
            if settings_type == 'integer':
                new_value = int(new_value)
            module.foreman_params['value'] = setting_value_to_str(new_value, settings_type)

        entity['value'] = setting_value_to_str(old_value, settings_type)

        entity = module.ensure_entity('settings', module.foreman_params, entity, state='present')

        if entity and new_value is not None:
            # Preserve the input type in the deprecated result for non-null values.
            entity['value'] = new_value

        module.exit_json(foreman_setting=entity)


if __name__ == '__main__':
    main()
