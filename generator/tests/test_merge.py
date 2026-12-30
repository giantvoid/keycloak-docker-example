from kcgen.merge import deep_merge


def test_deep_merge_dicts_and_replaces_lists():
    base = {"a": 1, "nested": {"x": 1, "y": 2}, "items": [1, 2]}
    overlay = {"nested": {"y": 9, "z": 3}, "items": [7], "b": 2}
    assert deep_merge(base, overlay) == {
        "a": 1,
        "nested": {"x": 1, "y": 9, "z": 3},
        "items": [7],
        "b": 2,
    }
