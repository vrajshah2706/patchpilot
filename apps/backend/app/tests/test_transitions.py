import pytest

from app.models.enums import (
    ALLOWED_TRANSITIONS,
    InvalidStatusTransition,
    ReviewStatus,
    can_transition,
    ensure_transition,
)

NON_TERMINAL = [ReviewStatus.QUEUED, ReviewStatus.FETCHING, ReviewStatus.ANALYZING]
TERMINAL = [ReviewStatus.COMPLETED, ReviewStatus.FAILED]


# Happy Path
# Passing inputs through parametrize into the function below
@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ReviewStatus.QUEUED, ReviewStatus.FETCHING),
        (ReviewStatus.FETCHING, ReviewStatus.ANALYZING),
        (ReviewStatus.ANALYZING, ReviewStatus.COMPLETED),
    ],
)
def test_happy_path_transitions_are_allowed(current, target):
    assert can_transition(current, target)


# Skipping States
@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ReviewStatus.QUEUED, ReviewStatus.ANALYZING),
        (ReviewStatus.QUEUED, ReviewStatus.COMPLETED),
        (ReviewStatus.FETCHING, ReviewStatus.COMPLETED),
    ],
)
def test_skipping_a_state_is_not_allowed(current, target):
    assert can_transition(current, target) is False


# Backward States
@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ReviewStatus.FETCHING, ReviewStatus.QUEUED),
        (ReviewStatus.ANALYZING, ReviewStatus.FETCHING),
        (ReviewStatus.ANALYZING, ReviewStatus.QUEUED),
    ],
)
def test_going_backwards_is_not_allowed(current, target):
    assert can_transition(current, target) is False


# Terminal States with no exits
# Inputs as Cartesian product of Terminal and all ReviewStatus
@pytest.mark.parametrize("current", TERMINAL)
@pytest.mark.parametrize("target", list(ReviewStatus))
def test_terminal_states_have_no_exits(current, target):
    assert can_transition(current, target) is False


# Non Terminal states -> Failed
@pytest.mark.parametrize("current", NON_TERMINAL)
def test_every_non_terminal_state_can_fail(current):
    assert can_transition(current, ReviewStatus.FAILED)


# Add new state without defining in ALLOWED_TRANSITIONS
def test_transition_table_covers_every_status():
    # Fails if you add a new ReviewStatus and forget to define its transitions.
    assert set(ALLOWED_TRANSITIONS) == set(ReviewStatus)


# Ensure transition returns target
def test_ensure_transition_returns_target_when_legal():
    result = ensure_transition(ReviewStatus.QUEUED, ReviewStatus.FETCHING)
    assert result is ReviewStatus.FETCHING


# Ensure transition raises InvalidStatusTransition
def test_ensure_transition_raises_when_illegal():
    with pytest.raises(InvalidStatusTransition) as exc_info:
        ensure_transition(ReviewStatus.COMPLETED, ReviewStatus.QUEUED)

    assert exc_info.value.current is ReviewStatus.COMPLETED
    assert exc_info.value.target is ReviewStatus.QUEUED
