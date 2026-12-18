# StatFlow Studio Plugin Exception (version 1.0)

*Additional permission under section 7 of the GNU Affero General Public License, version 3 ("AGPL").*

StatFlow Studio ("the Program") is licensed under the AGPL-3.0-or-later. As an additional permission, the
copyright holders of the Program grant you the following exception.

## Definitions
- **"Plugin API"** means the documented interfaces through which the Program loads extensions: the node
  manifest format (`node.yaml`, validated by `core/statflow_core/nodes/schema/node.schema.json`), the node
  implementation entry point `run(inputs, params, ctx)` together with the types in
  `statflow_core.nodes.types`, and the toolbox directory layout documented in `docs/developer/`.
- **"Plugin"** means a work that interacts with the Program only through the Plugin API, is distributed
  separately from the Program, and does not contain any part of the Program's source code other than
  verbatim copies of public interface declarations needed to use the Plugin API.

## Permission
You may create, use, distribute and license a Plugin under terms of your choice, including proprietary
terms, without the Plugin as a whole becoming subject to the AGPL, provided that:

1. the Plugin uses only the Plugin API to interact with the Program;
2. you do not modify the Program itself (any modified version of the Program remains under the AGPL); and
3. you do not distribute the Plugin in a way that suggests it is part of, or endorsed by, StatFlow Studio.

This exception does not alter the terms of the AGPL for the Program itself, and it does not apply to
works derived from the Program. When you distribute a modified version of the Program you may, at your
option, remove this exception from your version.
