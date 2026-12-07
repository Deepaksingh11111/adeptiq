"""Depth-adaptive lesson support: what a student sees ABOVE the shared notes depends on their mastery of the lesson's
concepts. Pure Python (no database); the route caches results.

* foundation  (mastery < 45%)  - the same ideas, step by step, in plain words, with a self-check
* standard    (45% - 80%)      - the notes as written, plus a revision summary
* advanced    (>= 80%)         - extension questions that connect ideas and probe edge cases
"""
from app.services import quizgen

FOUNDATION_BELOW, ADVANCED_FROM = 0.45, 0.80
LABEL = {"foundation": "Step-by-step support", "standard": "On track", "advanced": "Challenge track"}


def level_for(mastery):
    if mastery is None:
        return "standard"
    return "foundation" if mastery < FOUNDATION_BELOW else "advanced" if mastery >= ADVANCED_FROM else "standard"


def _facts(lesson):
    return quizgen.extract_facts(lesson)


def revision_summary(lesson):
    f = _facts(lesson)
    pts = f["statements"][:4] or [b for _, b in f["cards"]][:4]
    if not pts:
        return ""
    return "### Quick revision summary\n\n" + "\n".join(f"- {p}" for p in pts) + "\n"


def foundation_steps(lesson):
    f = _facts(lesson)
    steps = f["statements"][:5]
    if not steps and not f["cards"]:
        return ""
    md = [f"### Let's take {f['title']} one step at a time\n"]
    if steps:
        md.append("In plain words, here is what to hold on to:\n")
        md += [f"{i}. {s}" for i, s in enumerate(steps, 1)]
    if f["cards"]:
        md.append(f"\n**Try it yourself:** before reading on, answer this in one sentence: *{f['cards'][0][0]}*\n")
        md.append("**Check yourself**\n")
        md += [f"- **{q}** {a}" for q, a in f["cards"][:3]]
    return "\n".join(md) + "\n"


def challenge(lesson, other_titles=()):
    f = _facts(lesson)
    title = f["title"] or "this topic"
    md = [f"### Go further with {title}\n", "You have a strong grip on this, so here are questions that stretch it:\n"]
    if f["statements"]:
        md.append(f"- **Explain why.** In your own words, explain why this holds: “{f['statements'][-1]}”")
    md.append(f"- **Edge case.** Describe a situation where {title} would not behave as expected, and how you would notice.")
    others = [t for t in other_titles if t and t != title]
    if others:
        md.append(f"- **Connect.** How does {title} interact with {others[0]}? Sketch a small example that uses both.")
    md.append(f"- **Teach it.** Write a three-sentence explanation of {title} for a beginner, then list two mistakes they are likely to make.")
    return "\n".join(md) + "\n"


def support_for(level, lesson, other_titles=()):
    if level == "foundation":
        return foundation_steps(lesson)
    if level == "advanced":
        return challenge(lesson, other_titles)
    return ""
