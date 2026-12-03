"""Smoke test: the package imports and exposes its version."""


def test_package_has_version() -> None:
    import zethus

    assert isinstance(zethus.__version__, str)
    assert zethus.__version__
