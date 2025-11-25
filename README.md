# edict

`edict` is a tiny utility that provides an "enhanced dict" — a small wrapper
around Python's built-in ``dict`` that adds convenience helpers such as
attribute-style access, dotted deep-get/set, recursive walking, simple
transform/diff helpers, and XML rendering.

Usage example:

```py
from edict import edict

e = edict({'a': {'b': 1}})
e.set_deep('a.c', 2)
assert e.get_deep('a.b') == 1
print(e.to_xml(root_tag='root', indent_str='  '))
```

License
-------

This project is licensed under the MIT License. See the `LICENSE` file for
details.

Contributing
------------

Bug reports and PRs are welcome. Keep changes small and include tests.
