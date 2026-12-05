"""Knowledge tracing: Bayesian Knowledge Tracing (BKT) with evidence weighting.

Pure functions, no Flask/DB imports, so it is unit-testable. Mastery is a
probability in [0, 1] per (user, course, concept_tag).
"""
from datetime import timedelta

P_INIT = 0.30    # prior that a learner already knows a concept
P_LEARN = 0.15   # chance of learning from one practice opportunity
P_SLIP = 0.10    # knows it but answers wrong
P_GUESS = 0.20   # doesn't know it but answers right

MASTERED_P = 0.85        # "high mastery" gate
REMEDIATE_SCORE = 0.60   # concept score below this -> remedial micro-lessons
FAST_TRACK_SCORE = 0.85  # diagnostic above this -> advanced challenges unlocked


def update_mastery(p, correct, *, time_s=None, used_hint=False, difficulty="medium"):
    """One BKT step. Hint use and very fast answers weaken the evidence of knowing;
    hard questions answered correctly are stronger evidence (lower guess rate)."""
    guess, slip = P_GUESS, P_SLIP
    if used_hint:
        guess = min(0.6, guess + 0.25)
    if time_s is not None and time_s < 2.0:
        guess = min(0.6, guess + 0.10)
    if difficulty == "hard":
        guess = max(0.05, guess - 0.10)
    elif difficulty == "easy":
        guess = min(0.6, guess + 0.10)
    p = min(max(p, 0.01), 0.99)
    if correct:
        posterior = p * (1 - slip) / (p * (1 - slip) + (1 - p) * guess)
    else:
        posterior = p * slip / (p * slip + (1 - p) * (1 - guess))
    return min(max(posterior + (1 - posterior) * P_LEARN, 0.01), 0.99)


def review_interval(p):
    """Spaced-repetition style gap before the concept should be revised again."""
    if p < 0.50:
        return timedelta(days=1)
    if p < 0.75:
        return timedelta(days=3)
    if p < MASTERED_P:
        return timedelta(days=7)
    return timedelta(days=14)


def tier_for(p):
    """Question difficulty tier to serve at the current mastery level."""
    if p < 0.45:
        return "easy"
    if p < 0.75:
        return "medium"
    return "hard"
