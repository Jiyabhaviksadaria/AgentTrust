import sys
import os
import importlib.util

ROOT_DIR = os.path.abspath(os.path.dirname(__file__))

MAPPINGS = {
    'agent_adapters': 'agent-adapters',
    'evaluation_engine': 'evaluation-engine',
    'trust_engine': 'trust-engine',
    'risk_engine': 'risk-engine'
}


class HyphenModuleImporter:
    """Import hook allowing Python to seamlessly import hyphenated folders as module packages."""

    def find_spec(self, fullname, path, target=None):
        parts = fullname.split('.')
        top = parts[0]
        if top in MAPPINGS:
            real_top = MAPPINGS[top]
            real_path = os.path.join(ROOT_DIR, real_top, *parts[1:])
            if os.path.isdir(real_path):
                init_file = os.path.join(real_path, '__init__.py')
                return importlib.util.spec_from_file_location(fullname, init_file, submodule_search_locations=[real_path])
            elif os.path.isfile(real_path + '.py'):
                return importlib.util.spec_from_file_location(fullname, real_path + '.py')
        return None


# Install meta path import hook if not already present
if not any(isinstance(h, HyphenModuleImporter) for h in sys.meta_path):
    sys.meta_path.insert(0, HyphenModuleImporter())

if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
