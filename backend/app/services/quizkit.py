"""Quiz toolkit shared by module quizzes, teacher class quizzes and public quizzes.

Pure Python: no Flask and no database imports, so every function here is unit-testable.

Three question formats (``qtype``):

* ``mcq``   - multiple choice. ``options`` + ``correct_index``.
* ``fill``  - fill in the blank. ``prompt`` holds one ``_____`` blank, ``data = {"answers": [accepted, ...]}``.
* ``match`` - match the following. ``data = {"left": [...], "right": [...], "answer": [...]}`` where ``right`` is
  already in shuffled display order and ``answer[k]`` is the index in ``right`` that belongs to ``left[k]``.

A "question dict" (``qdict``) is the plain-dict form of a stored question; every function works on that form.
"""
import random
import re
import unicodedata
from collections import Counter

QTYPES = ("mcq", "fill", "match")
TYPE_LABEL = {"mcq": "Multiple choice", "fill": "Fill in the blank", "match": "Match the following"}
BLANK = "_____"
_BLANK_RE = re.compile(r"_{3,}|\[\s*blank\s*\]|\(\s*blank\s*\)", re.I)
WEAK_BELOW = 60  # a concept answered below this percentage counts as a weak topic


# ------------------------------------------------------------------ small helpers
def clip(v, n):
    return str(v if v is not None else "").strip()[:n]


def letter(i):
    return "ABCDEFGH"[i] if isinstance(i, int) and 0 <= i < 8 else "?"


def pretty(tag):
    return str(tag or "").replace("_", " ").strip().title()


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def norm_text(s):
    """Lower-case, strip punctuation / extra spaces / a leading article. Used to compare typed answers."""
    s = unicodedata.normalize("NFKC", str(s or "")).casefold()
    s = re.sub(r"[-/]", " ", s)
    s = re.sub(r"[^\w\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return re.sub(r"^(the|a|an)\s+", "", s)


def _within_one(a, b):
    """True when the two strings differ by at most one inserted, deleted or replaced character."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]:
            return True                      # two neighbouring letters swapped ("recursoin")
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = j = edits = 0
    while i < la and j < lb:
        if a[i] == b[j]:
            i += 1
            j += 1
            continue
        edits += 1
        if edits > 1:
            return False
        if la == lb:
            i += 1
        j += 1
    return edits + (lb - j) + (la - i) <= 1


def fill_ok(given, accepted):
    """A typed answer is right if it matches an accepted answer (ignoring case/punctuation). Long answers
    (7+ characters) also tolerate one typo."""
    g = norm_text(given)
    if not g:
        return False
    for a in accepted or []:
        n = norm_text(a)
        if not n:
            continue
        if g == n or (len(n) >= 7 and _within_one(g, n)):
            return True
    return False


# ------------------------------------------------------------------ model <-> dict
def qdict(obj):
    """Plain-dict view of a Question / ClassQuizQuestion row (or an already-plain dict)."""
    if isinstance(obj, dict):
        d = dict(obj)
        d.setdefault("qtype", "mcq")
        d.setdefault("options", [])
        d.setdefault("data", {})
        return d
    g = lambda n, default=None: getattr(obj, n, default)  # noqa: E731
    return {"id": g("id"), "qtype": g("qtype") or "mcq", "prompt": g("prompt") or "", "options": list(g("options") or []),
            "correct_index": g("correct_index") or 0, "data": dict(g("data") or {}), "explanation": g("explanation") or "",
            "hint": g("hint") or "", "concept_tag": g("concept_tag") or g("topic") or None, "difficulty": g("difficulty")}


def public_view(q):
    """What a student may see BEFORE submitting: never the answer."""
    q = qdict(q)
    out = {"id": q.get("id"), "qtype": q["qtype"], "prompt": q["prompt"], "hint": q.get("hint") or "",
           "concept_tag": q.get("concept_tag"), "difficulty": q.get("difficulty")}
    if q["qtype"] == "mcq":
        out["options"] = q["options"]
    elif q["qtype"] == "match":
        out["left"] = list((q["data"] or {}).get("left") or [])
        out["right"] = list((q["data"] or {}).get("right") or [])
    return out


# ------------------------------------------------------------------ answers + grading
def normalize_answer(q, raw):
    """Coerce whatever the client sent into the canonical answer for this question type, or None if unanswered."""
    q = qdict(q)
    t = q["qtype"]
    if t == "mcq":
        return raw if _is_int(raw) and 0 <= raw < len(q["options"]) else None
    if t == "fill":
        s = clip(raw, 200) if isinstance(raw, str) else ""
        return s or None
    if t == "match":
        data = q["data"] or {}
        n_left, n_right = len(data.get("left") or []), len(data.get("right") or [])
        if not isinstance(raw, list):
            return None
        out = [raw[k] if k < len(raw) and _is_int(raw[k]) and 0 <= raw[k] < n_right else None for k in range(n_left)]
        return out if any(v is not None for v in out) else None
    return None


def is_correct(q, ans):
    q = qdict(q)
    if ans is None:
        return False
    t = q["qtype"]
    if t == "mcq":
        return ans == q["correct_index"]
    if t == "fill":
        return fill_ok(ans, (q["data"] or {}).get("answers"))
    if t == "match":
        return list(ans) == list((q["data"] or {}).get("answer") or [])
    return False


def review_item(q, raw):
    """Grade one answer and return a self-contained record (used for results, history, reports and teacher sync).
    Contains the correct answer, so it is only ever sent AFTER submission."""
    q = qdict(q)
    t = q["qtype"]
    ans = normalize_answer(q, raw)
    ok = is_correct(q, ans)
    item = {"question_id": q.get("id"), "qtype": t, "prompt": q["prompt"], "concept_tag": q.get("concept_tag"),
            "difficulty": q.get("difficulty"), "explanation": q.get("explanation") or "", "is_correct": ok,
            "correct": ok, "answered": ans is not None}
    if t == "mcq":
        opts = q["options"]
        ci = q["correct_index"]
        item.update(options=opts, chosen_index=ans, correct_index=ci,
                    your_answer=opts[ans] if ans is not None else None, correct_answer=opts[ci] if 0 <= ci < len(opts) else "")
    elif t == "fill":
        accepted = list((q["data"] or {}).get("answers") or [])
        item.update(chosen_index=None, accepted=accepted, your_answer=ans,
                    correct_answer=accepted[0] if accepted else "")
    else:
        data = q["data"] or {}
        left, right, key = list(data.get("left") or []), list(data.get("right") or []), list(data.get("answer") or [])
        given = ans if ans is not None else [None] * len(left)
        pairs = []
        for k, lft in enumerate(left):
            g = given[k] if k < len(given) else None
            pairs.append({"left": lft, "your": right[g] if g is not None else None,
                          "correct": right[key[k]] if k < len(key) else "", "ok": g is not None and k < len(key) and g == key[k]})
        item.update(chosen_index=None, left=left, right=right, pairs=pairs,
                    your_answer="; ".join(f"{p['left']} -> {p['your'] or '(blank)'}" for p in pairs) if ans is not None else None,
                    correct_answer="; ".join(f"{p['left']} -> {p['correct']}" for p in pairs))
    return item


def score_items(questions, answers_by_qid):
    """Grade every question (unanswered counts as wrong). Returns (items, correct_count)."""
    items = [review_item(q, answers_by_qid.get(qdict(q).get("id"))) for q in questions]
    return items, sum(1 for i in items if i["is_correct"])


# ------------------------------------------------------------------ weak topics / snapshots
def concept_breakdown(items):
    """Per concept: how many of the answered/unanswered questions were right."""
    agg = {}
    for it in items:
        tag = it.get("concept_tag")
        if not tag:
            continue
        a = agg.setdefault(tag, [0, 0])
        a[1] += 1
        a[0] += 1 if it.get("is_correct") else 0
    return [{"concept": tag, "label": pretty(tag), "correct": c, "total": n, "pct": round(100.0 * c / n)}
            for tag, (c, n) in sorted(agg.items())]


def weak_topics(items, below=WEAK_BELOW):
    return sorted((b for b in concept_breakdown(items) if b["pct"] < below), key=lambda b: (b["pct"], b["concept"]))


def build_snapshot(meta, items):
    """Everything needed to show or re-download a finished attempt later, even if the questions are edited."""
    return {"meta": dict(meta), "items": items, "breakdown": concept_breakdown(items), "weak_topics": weak_topics(items)}


# ------------------------------------------------------------------ building questions
def _base(qtype, prompt, explanation, hint, extra):
    d = {"qtype": qtype, "prompt": prompt, "options": [], "correct_index": 0, "data": {}, "explanation": explanation, "hint": hint}
    d.update({k: v for k, v in extra.items() if v is not None})
    return d


def make_mcq(prompt, options, correct_index, explanation="", hint="", **extra):
    d = _base("mcq", prompt, explanation, hint, extra)
    d["options"], d["correct_index"] = list(options), correct_index
    return d


def make_fill(prompt, answers, explanation="", hint="", **extra):
    d = _base("fill", prompt, explanation, hint, extra)
    d["data"] = {"answers": list(answers)}
    return d


def make_match(prompt, pairs, explanation="", hint="", rng=None, **extra):
    """``pairs`` = [(left, right), ...] in the CORRECT order. The right column is shuffled here (never left in
    the original order) and the answer key is recorded against the shuffled order."""
    rng = rng or random.Random()
    n = len(pairs)
    order = list(range(n))
    for _ in range(20):
        rng.shuffle(order)
        if n < 2 or order != list(range(n)):
            break
    if n >= 2 and order == list(range(n)):          # absolute fallback: rotate by one
        order = order[1:] + order[:1]
    d = _base("match", prompt, explanation, hint, extra)
    d["data"] = {"left": [p[0] for p in pairs], "right": [pairs[i][1] for i in order],
                 "answer": [order.index(k) for k in range(n)]}
    return d


def _clean_strs(values, limit):
    out, seen = [], set()
    for v in values or []:
        s = clip(v, limit)
        if s and norm_text(s) not in seen:
            seen.add(norm_text(s))
            out.append(s)
    return out


def clean_item(raw, qtype, rng=None, min_pairs=3, max_pairs=6, **extra):
    """Validate one raw dict (from a model or a form) into a canonical question dict, or return None if unusable."""
    try:
        if not isinstance(raw, dict):
            return None
        prompt = clip(raw.get("prompt"), 600)
        if len(prompt) < 5:
            return None
        expl, hint = clip(raw.get("explanation"), 1500), clip(raw.get("hint"), 500)
        if qtype == "mcq":
            opts = raw.get("options")
            ci = raw.get("correct_index")
            if not isinstance(opts, list) or not 2 <= len(opts) <= 6 or not _is_int(ci) or not 0 <= ci < len(opts):
                return None
            opts = [clip(o, 300) for o in opts]
            if any(not o for o in opts) or len({norm_text(o) for o in opts}) != len(opts):
                return None
            return make_mcq(prompt, opts, ci, expl, hint, **extra)
        if qtype == "fill":
            answers = raw.get("answers")
            if not isinstance(answers, list):
                answers = [raw.get("answer")] + list(raw.get("alt_answers") or [])
            answers = _clean_strs(answers, 80)
            if not answers or len(_BLANK_RE.findall(prompt)) != 1:
                return None
            prompt = _BLANK_RE.sub(BLANK, prompt)
            rest = norm_text(_BLANK_RE.sub(" ", prompt))
            if len(norm_text(answers[0])) >= 3 and re.search(r"\b" + re.escape(norm_text(answers[0])) + r"\b", rest):
                return None                      # the answer is already visible in the sentence
            return make_fill(prompt, answers, expl, hint, **extra)
        if qtype == "match":
            pairs = []
            for p in raw.get("pairs") or []:
                if isinstance(p, dict):
                    l, r = clip(p.get("left"), 120), clip(p.get("right"), 160)
                elif isinstance(p, (list, tuple)) and len(p) == 2:
                    l, r = clip(p[0], 120), clip(p[1], 160)
                else:
                    return None
                if not l or not r:
                    return None
                pairs.append((l, r))
            if not min_pairs <= len(pairs) <= max_pairs:
                return None
            if len({norm_text(p[0]) for p in pairs}) != len(pairs) or len({norm_text(p[1]) for p in pairs}) != len(pairs):
                return None
            return make_match(prompt, pairs, expl, hint, rng=rng, **extra)
    except (TypeError, ValueError, AttributeError):
        return None
    return None


# ------------------------------------------------------------------ mix, shuffle, balance
def plan_counts(total):
    """Split ``total`` questions as evenly as possible across the three formats (extras go to mcq, then fill)."""
    base, extra = divmod(max(0, int(total)), 3)
    c = [base, base, base]
    for i in range(extra):
        c[i] += 1
    return {"mcq": c[0], "fill": c[1], "match": c[2]}


def position_plan(n, rng, k=4):
    """Target slots (0..k-1) for the correct answer of n multiple-choice questions. Slots are used as evenly as
    possible and the same slot never appears twice in a row."""
    counts = [n // k] * k
    for slot in rng.sample(range(k), n % k):
        counts[slot] += 1
    plan, prev = [], None
    for _ in range(n):
        options = [s for s in range(k) if counts[s] > 0 and s != prev] or [s for s in range(k) if counts[s] > 0]
        top = max(counts[s] for s in options)               # take from the fullest slot so we never get stuck
        slot = rng.choice([s for s in options if counts[s] == top])
        counts[slot] -= 1
        plan.append(slot)
        prev = slot
    return plan


def balance_mcq(questions, rng=None):
    """Re-place each multiple-choice question's correct option so answers never form a pattern such as A,A,A,A."""
    rng = rng or random.Random()
    mcqs = [q for q in questions if q["qtype"] == "mcq" and len(q["options"]) >= 2]
    for q, slot in zip(mcqs, position_plan(len(mcqs), rng)):
        opts = q["options"]
        slot = min(slot, len(opts) - 1)
        correct = opts[q["correct_index"]]
        others = [o for i, o in enumerate(opts) if i != q["correct_index"]]
        rng.shuffle(others)
        q["options"] = others[:slot] + [correct] + others[slot:]
        q["correct_index"] = slot
    return questions


def mix_order(questions, rng=None):
    """Interleave the three formats (random order inside each round) instead of grouping them by type."""
    rng = rng or random.Random()
    groups = {t: [q for q in questions if q["qtype"] == t] for t in QTYPES}
    for g in groups.values():
        rng.shuffle(g)
    out = []
    while any(groups.values()):
        types = [t for t in QTYPES if groups[t]]
        rng.shuffle(types)
        for t in types:
            out.append(groups[t].pop())
    return out


def qkey(q):
    """Identity of a question for de-duplication. Match questions share a generic prompt, so their items count too."""
    q = qdict(q)
    extra = " " + " ".join((q["data"] or {}).get("left") or []) if q["qtype"] == "match" else ""
    return norm_text(q["prompt"] + extra)


def finalize(questions, rng=None):
    """Drop duplicate questions, balance answer positions, interleave the formats."""
    rng = rng or random.Random()
    seen, uniq = set(), []
    for q in questions:
        key = qkey(q)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(q)
    return mix_order(balance_mcq(uniq, rng), rng)


def type_counts(questions):
    c = Counter(q["qtype"] for q in questions)
    return {t: c.get(t, 0) for t in QTYPES}


def correct_positions(questions):
    """Letters of the correct option of each MCQ, in order (for tests and sanity checks)."""
    return [letter(q["correct_index"]) for q in questions if q["qtype"] == "mcq"]
