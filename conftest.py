"""Keep a developer's real `.env` and exported settings out of the tests.

Runs before any test module imports the apps, so module-level settings
(such as the cache season) see the defaults too.
"""
import os

os.environ['DFPL_ENV_FILE'] = os.devnull
for _name in list(os.environ):
    if _name.startswith(('DFPL_', 'MATAROA_')) and _name != 'DFPL_ENV_FILE':
        del os.environ[_name]
