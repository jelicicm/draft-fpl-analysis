import json
from pathlib import Path

import pytest

from draft_fpl_live.scoring import Inputs

FIXTURES = Path(__file__).parent / 'fixtures'


def load_inputs(gw):
    return Inputs.from_dict(json.loads((FIXTURES / f'gw{gw}.json').read_text()))


@pytest.fixture
def gw7():
    return load_inputs(7)


def element_id(inputs, web_name):
    return next(e['id'] for e in inputs.bootstrap['elements'] if e['web_name'] == web_name)
