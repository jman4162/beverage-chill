import pytest

from beverage_chill.environments import freezer
from beverage_chill.estimate import estimate


def test_plot_curve_draws_lines() -> None:
    pytest.importorskip("matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    from beverage_chill.plot import plot_curve

    e = estimate("ipa", "can-12oz", 21.0, environment=freezer(-18, "typical"), towel=True)
    ax = plot_curve(e, units="C")
    assert len(ax.get_lines()) >= 1
    assert "°C" in ax.get_ylabel()


def test_plot_without_matplotlib_message(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins

    real_import = builtins.__import__

    def fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name.startswith("matplotlib"):
            raise ImportError("no matplotlib")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", fake_import)
    from beverage_chill.plot import plot_curve

    e = estimate("ipa", "can-12oz", 21.0, target_c=10.0, environment=freezer(-18, "typical"))
    with pytest.raises(ImportError, match=r"beverage-chill\[viz\]"):
        plot_curve(e)
