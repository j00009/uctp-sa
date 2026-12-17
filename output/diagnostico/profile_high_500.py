import cProfile
from uctp_sa.experiment import run_experiment


def main():
    profiler = cProfile.Profile()
    profiler.enable()
    run_experiment(profile="high", seeds=[2027], iterations=500, init="baseline", workers=1, configs=["a"])
    profiler.disable()
    profiler.dump_stats("output/diagnostico/high_500.prof")


if __name__ == "__main__":
    main()
