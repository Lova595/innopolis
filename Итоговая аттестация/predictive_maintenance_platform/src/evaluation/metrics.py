from dataclasses import dataclass


@dataclass(frozen=True)
class ErrorCosts:
    false_positive: float
    false_negative: float
    true_positive_action: float = 0.0


def expected_error_cost(
    false_positives: int,
    false_negatives: int,
    true_positives: int,
    costs: ErrorCosts,
) -> float:
    """Calculate the operational cost associated with a decision threshold."""
    return (
        false_positives * costs.false_positive
        + false_negatives * costs.false_negative
        + true_positives * costs.true_positive_action
    )
