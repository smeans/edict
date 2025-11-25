"""edict.py

Lightweight enhanced dictionary utilities.

This module exposes the ``edict`` class — a thin wrapper around Python's
built-in ``dict`` that adds convenience features such as dot-style attribute
access, deep get/set by dotted keys, recursive walking, transformation and
simple diffing. The goal is a small, well-documented single-file utility that
is easy to publish to PyPI.
"""

from __future__ import annotations

import io
import json
from typing import Any

__all__ = ["edict"]

def escape_xml(s):
    s = s.replace("<", "&lt;")
    s = s.replace(">", "&gt;")
    s = s.replace("&", "&amp;")
    s = s.replace("\"", "&quot;")
    s = s.replace("'", "&apos;")
    return s



class edict(dict):
    """Enhanced dictionary with support for transformations, dot accessors,
    and other useful utility methods.

    The class behaves like a normal dictionary but allows attribute-style
    access (``e.foo`` is equivalent to ``e['foo']``) and provides helpers for
    working with nested structures.
    """

    __getattr__ = dict.get
    __setattr__ = dict.__setitem__
    __delattr__ = dict.__delitem__

    @classmethod
    def from_json(cls, s):
        """Load an ``edict`` from JSON.

        Accepts a JSON string. Nested JSON objects will be converted to ``edict`` instances.
        """

        def wd(d):
            return cls(d)

        return json.loads(s, object_hook=wd) if isinstance(o, str) else json.load(o, object_hook=wd)

    @classmethod
    def to_edict(cls, o):
        """Recursively convert plain dicts/lists into ``edict`` instances.

        This helper is used internally by the constructor to ensure nested
        mapping objects become ``edict`` objects.
        """

        if isinstance(o, dict) and not isinstance(o, edict):
            new_edict = edict()

            for key, value in o.items():
                new_edict[key] = cls.to_edict(value)

            return new_edict
        elif isinstance(o, list):
            new_list = list()
            for i in o:
                new_list.append(cls.to_edict(i))
            o = new_list

        return o

    @classmethod
    def _skip_arrays(cls, o):
        """If ``o`` is a single-element list, unwrap it repeatedly.

        This is a convenience used by the deep accessors to treat a list with
        one element as if it were that element for lookup purposes.
        """

        while type(o) is list and len(o) == 1:
            o = o[0]

        return o

    def __init__(self, data=None):
        """Create a new ``edict``.

        If ``data`` is provided it will be converted into nested ``edict``
        instances where appropriate.
        """

        super().__init__()

        if data:
            self.update(edict.to_edict(data))

    def clone(self):
        """Return a deep copy of this ``edict`` via JSON serialization."""

        return edict.from_json(json.dumps(self))

    def exists_deep(self, k, skip_arrays=True):
        """Return True if a dotted key path exists in this mapping.

        Example: ``e.exists_deep('a.b.c')`` returns True if ``e['a']['b']['c']``
        exists. It supports single-element list unwrapping with ``skip_arrays``.
        """

        d = self
        ka = k.split('.')
        for kc in ka:
            if not kc in d:
                return False

            if skip_arrays:
                d = edict._skip_arrays(d[kc])
            else:
                d = d[kc]

        return True

    def set_deep(self, k, v, skip_arrays=True):
        """Set a value by dotted key path, creating intermediate mappings.

        If ``skip_arrays`` is True then single-element lists are unwrapped
        during traversal.
        """

        d = self
        ka = k.split('.')
        for kc in ka[:-1]:
            if not kc in d:
                d[kc] = edict()

            if skip_arrays:
                d = edict._skip_arrays(d[kc])
            else:
                d = d[kc]

        d[ka[-1]] = v

    def get_deep(self, k, skip_arrays=True):
        """Retrieve a value by dotted key path or ``None`` if not present."""

        d = self
        ka = k.split('.')
        for kc in ka:
            if not kc in d:
                return None

            d = edict._skip_arrays(d[kc]) if skip_arrays else d[kc]

        return d

    def walk(self, walk_fn):
        """
        Recursively walk the edict and all contained dictionaries.

        The function will also process all lists.

        Args:
            walk_fn -- A callback that receives the current dictionary to
                    be processed. fn(d, k, v) where d is the current dict, k is
                    the current key and v is the current value
        """
        def walk_worker(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if isinstance(v, dict):
                        walk_fn(o, k, v)
                    walk_worker(v)
            elif isinstance(o, list):
                for i in o:
                    walk_worker(i)

        walk_worker(self)

    def deep_walk(self, deep_walk_fn):
        """
        Recursively walk the edict and all contained dictionaries, providing a
        fully-qualified path to the current node.

        The function will also process all lists.

        Args:
            walk_fn -- A callback that receives the current dictionary to
                    be processed. fn(k, v) where d is the current dict, k is
                    the current full-qualified key and v is the current value.
        """
        def make_path(path, k):
            return '%s.%s' % (path, k) if path else k

        def deep_walk_worker(path, o):
            if isinstance(o, dict):
                for k, v in o.items():
                    deep_key = make_path(path, k)

                    if isinstance(v, dict):
                        deep_walk_fn(deep_key, v)

                    deep_walk_worker(deep_key, v)
            elif isinstance(o, list):
                for i in o:
                    deep_walk_worker(path, i)

        deep_walk_worker('', self)


    def transform(self, filter_fn, transform_fn):
        """
        Transform the edict by recursively visiting each element and
        calling a a transformation function.

        Args:
            filter_fn -- Filter function: filter_fn(k, v): A callback that
                    receives the current key and value and returns True if the
                    pair should be transformed or False if it should be ignored.
            transform_fn -- Transform function: transform_fn(k, v): A callback
                    that receives the current key and value and returns either
                    a tuple with the new key/value pair or (None, None) if the
                    key/value pair should be suppressed.
        """
        def transform_worker(oin):
            oout = oin

            if isinstance(oin, dict):
                oout = edict()
                for k, v in oin.items():
                    if filter_fn(k, v):
                        r = transform_fn(k, v)
                        if isinstance(r, tuple):
                            k, v = r
                        else:
                            v = r
                    if k is not None:
                        oout[k] = transform_worker(v)
            elif isinstance(oin, list):
                oout = []
                for i in oin:
                    oout.append(transform_worker(i))

            return oout

        return transform_worker(self)

    def cowalk(self, d, fn):
        """
        Recursively visit another dictionary in lock-step.

        Args:
            d -- Target dictionary to be visited.
            fn -- Visitor callback function: fn(k, ld, rd) where k is the current
                key being visited, ld (left dictionary) is the left-side
                parent dictionary and rd (right dictionary) is right-side target
                dictionary.

        This method visits each node of the current dictionary tree in lock-step
        with another dictionary (d), calling a provided call back function (fn).
        """
        def cowalk_worker(l, r):
            if isinstance(r, dict):
                for k, v in l.items():
                    if k in r:
                        fn(k, l, r)
                        cowalk_worker(l[k], r[k])
            elif isinstance(r, list):
                for i in range(min(len(l), len(r))):
                    cowalk_worker(l[i], r[i])


        cowalk_worker(self, d)

    def diff(self, d, left_label='_left', right_label='_right'):
        """
        Return a new edict containing the diff between this dictionary (left)
        and a target dictionary (right).

        Args:
            d -- Target dictionary to compare against (the 'right' side).
            left_label -- Field name for left side of diff dictionary (default
                '_left').
            right_label -- Field name for right side of diff dictionary (default
                '_right').
        """
        def diff_worker(l, r):
            o = None

            if isinstance(l, dict) and isinstance(r, dict):
                o = edict()

                for k, v in l.items():
                    if k in r:
                        if isinstance(l, dict) or isinstance(l, list):
                            ret = diff_worker(l[k], r[k])

                            if ret:
                                o[k] = ret
                        elif l[k] != r[k]:
                            o[k] = {left_label: l[k], right_label: r[k]}
            elif isinstance(l, list) and isinstance(r, list):
                o = []
                for i in range(min(len(l), len(r))):
                    ret = diff_worker(l[i], r[i])
                    if ret:
                        o.append(ret)
            else:
                if l != r:
                    o = {left_label: l, right_label: r}

            return o

        return diff_worker(self, d)

    def strip(self, match=None):
        """
        Return a new edict where all keys that contain value match are removed.
        """
        def strip_filter(k, v):
            return (v is None if match is None
                else match(v) if callable(match)
                else v == match)

        return self.transform(strip_filter, lambda k, v: (None, None))

    def to_xml(self, root_tag=None, indent_str='', indent_level=0, line_ending='\n'):
        f = io.StringIO()

        def writeln(s):
            f.write(f'{indent_str*indent_level}{s}')
            if indent_str:
                f.write(line_ending)

        def is_leaf(o):
            return not (isinstance(o, list) or isinstance(o, dict))

        def to_xml_worker(o):
            nonlocal indent_level

            if isinstance(o, dict):
                for k, v in o.items():
                    if is_leaf(v):
                        writeln(f'<{k}>{escape_xml(str(v))}</{k}>')
                    else:
                        writeln(f'<{k}>')
                        indent_level += 1
                        to_xml_worker(v)
                        indent_level -= 1
                        writeln(f'</{k}>')
            elif isinstance(o, list):
                for item in o:
                    to_xml_worker(item)
            else:
                f.write(str(o))

        if root_tag:
            writeln(f'<{root_tag}>')
            indent_level += 1

        to_xml_worker(self)

        if root_tag:
            indent_level -= 1
            writeln(f'</{root_tag}>')

        return f.getvalue()

