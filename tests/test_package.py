import cs2_agent


def test_package_version_is_defined() -> None:
    assert isinstance(cs2_agent.__version__, str)
    assert cs2_agent.__version__ != ""
