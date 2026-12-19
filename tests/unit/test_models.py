def test_residual_plot_draws_at_most_5000_points():
    import importlib.util

    import numpy as np

    from statflow_core.nodes.registry import get_registry

    impl = get_registry().get("stats.linear_regression").directory / "impl.py"
    spec = importlib.util.spec_from_file_location("lr_impl", impl)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    x = np.arange(20_000, dtype=float)
    chart = mod.residual_chart(x, -x)
    assert len(chart["data"]["values"]) == 5000 and "5000 of 20000" in chart["description"]
    assert len(mod.residual_chart(x[:300], x[:300])["data"]["values"]) == 300
