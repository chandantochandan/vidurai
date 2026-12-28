"""Vidurai Evaluation & Benchmark Suite (V-CORE-01)."""

__all__ = ["BenchmarkReport", "ScenarioResult", "run_benchmark"]


def __getattr__(name: str):
    if name in __all__:
        from vidurai.eval import benchmark
        return getattr(benchmark, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
