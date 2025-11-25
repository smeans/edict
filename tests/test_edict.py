import pytest

from edict import edict


def test_set_get_deep_exists():
    e = edict()
    e.set_deep('a.b.c', 1)
    assert e.get_deep('a.b.c') == 1
    assert e.exists_deep('a.b.c')


def test_to_xml_basic():
    e = edict({'a': {'b': 'x'}})
    xml = e.to_xml(root_tag='root', indent_str='  ')
    assert '<root>' in xml
    assert '<a>' in xml and '<b>' in xml and 'x' in xml


def test_clone_and_structure():
    data = {'x': {'y': [ {'z': 3} ]}}
    e = edict(data)
    c = e.clone()
    assert isinstance(c, edict)
    assert c['x']['y'][0]['z'] == 3
