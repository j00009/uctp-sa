from uctp_sa.baseline import build_greedy_baseline
from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.verifier import verify_solution


def test_greedy_baseline_is_independent_and_feasible():
    instance, reference = generate_instance(config_from_profile("low", seed=1001))

    baseline = build_greedy_baseline(instance)

    assert baseline["assignments"] != reference["assignments"]
    report = verify_solution(instance, baseline)
    assert report["feasible"] is True
    assert report["hard_conflicts"] == 0
