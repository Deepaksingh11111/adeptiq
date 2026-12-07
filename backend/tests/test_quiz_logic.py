"""Quiz toolkit + generator: formats, grading, balanced answer positions, fresh retries (pure logic, no database)."""
import random, collections
from app.services import quizgen as qg, quizkit as qk

LESSONS = [
 {"id": 1, "title": "Merge Sort", "concept_tags": ["merge_sort"], "cheat_sheet": "",
  "content_md": "# Merge Sort\n\nMerge sort is a divide and conquer algorithm that splits the array into halves.\n\n- **Divide**: split the array into two halves of nearly equal size.\n- **Merge**: combine two sorted halves into a single sorted array in linear time.\n- Merge sort runs in O(n log n) time in the worst case.\n- Merge sort is stable because ties are taken from the left half.\n- The standard array version needs O(n) extra space for the temporary buffer.\n",
  "flashcards": [{"front": "Merge sort worst case?", "back": "O(n log n)"}, {"front": "Is merge sort stable?", "back": "Yes, ties take from the left half."}]},
 {"id": 2, "title": "Binary Search", "concept_tags": ["binary_search"], "cheat_sheet": "",
  "content_md": "# Binary Search\n\nBinary search finds an item in a sorted array by repeatedly halving the search range.\n\n- Binary search requires the array to be sorted.\n- Each step compares the target with the middle element and discards half of the range.\n- Binary search runs in O(log n) time.\n- A safe midpoint is lo + (hi - lo) // 2 which avoids integer overflow.\n",
  "flashcards": [{"front": "Binary search precondition?", "back": "The input must be sorted."}, {"front": "Binary search time?", "back": "O(log n)"}]},
 {"id": 3, "title": "Greedy Strategy", "concept_tags": ["greedy_strategy"], "cheat_sheet": "",
  "content_md": "# Greedy Algorithms\n\nA greedy algorithm picks the locally best choice at every step.\n\n**Activity selection**: sort the activities by earliest finish time and take every compatible activity.\n\nGreedy works for fractional knapsack but fails for 0/1 knapsack.\n\nHuffman coding is a greedy algorithm that builds an optimal prefix code.\n",
  "flashcards": [{"front": "Activity selection sorts by?", "back": "Earliest finish time."}, {"front": "Greedy fails on which knapsack?", "back": "The 0/1 knapsack."}]},
]

def test_mixed_formats_and_shuffled_answers():
    letters_seen = collections.Counter()
    for seed in range(300):
        qs = qg.generate_quiz(LESSONS, {}, per_type=3, use_llm=False, rng=random.Random(seed))
        c = qk.type_counts(qs)
        assert all(v >= 2 for v in c.values()), (seed, c)           # all three formats present, balanced-ish
        assert sum(c.values()) == 9
        pos = qk.correct_positions(qs)
        for a, b in zip(pos, pos[1:]):
            assert a != b, (seed, pos)                              # never A,A or B,B back to back
        assert len(set(pos)) >= min(3, len(pos)), (seed, pos)        # spread over several slots
        letters_seen.update(pos)
        assert len({qk.qkey(q) for q in qs}) == len(qs)             # no duplicates
        for q in qs:
            if q["qtype"] == "match":
                assert q["data"]["right"] != [q["data"]["right"][i] for i in q["data"]["answer"]] or len(q["data"]["left"]) < 2
                assert sorted(q["data"]["answer"]) == list(range(len(q["data"]["left"])))
            if q["qtype"] == "fill":
                assert q["prompt"].count(qk.BLANK) == 1
            if q["qtype"] == "mcq":
                assert len(q["options"]) == 4 and len(set(map(qk.norm_text, q["options"]))) == 4
    assert min(letters_seen.values()) > 0 and set(letters_seen) == set("ABCD")
    # distribution roughly even over 300 quizzes
    tot = sum(letters_seen.values())
    for l, n in letters_seen.items():
        assert 0.18 < n / tot < 0.32, (l, n / tot)

def test_types_interleaved_not_grouped():
    runs = []
    for seed in range(50):
        qs = qg.generate_quiz(LESSONS, {}, per_type=3, use_llm=False, rng=random.Random(seed))
        t = [q["qtype"] for q in qs]
        assert t != sorted(t, key=qk.QTYPES.index)                  # not simply grouped by type
        runs.append(max(len(list(g)) for _, g in __import__("itertools").groupby(t)))
    assert max(runs) <= 3

def test_grading_all_types():
    mcq = qk.make_mcq("Pick b", ["a", "b", "c", "d"], 1, "because")
    fill = qk.make_fill("Merge sort runs in _____ time.", ["O(n log n)", "n log n"])
    match = qk.make_match("Match", [("A", "1"), ("B", "2"), ("C", "3")], rng=random.Random(1))
    for i, q in enumerate((mcq, fill, match)): q["id"] = i + 1
    assert qk.review_item(mcq, 1)["is_correct"] and not qk.review_item(mcq, 0)["is_correct"]
    assert not qk.review_item(mcq, None)["answered"] and not qk.review_item(mcq, True)["answered"] and qk.review_item(mcq, 9)["answered"] is False
    assert qk.review_item(fill, " o(n log n) ")["is_correct"] and qk.review_item(fill, "N LOG N")["is_correct"]
    assert not qk.review_item(fill, "n squared")["is_correct"] and not qk.review_item(fill, "")["answered"]
    right, key = match["data"]["right"], match["data"]["answer"]
    assert qk.review_item(match, list(key))["is_correct"]
    wrong = list(key); wrong[0], wrong[1] = wrong[1], wrong[0]
    r = qk.review_item(match, wrong); assert not r["is_correct"] and r["answered"] and [p["ok"] for p in r["pairs"]] == [False, False, True]
    assert qk.review_item(match, [None, None, None])["answered"] is False and qk.review_item(match, "x")["answered"] is False
    # the correct pairing really is left[k] <-> original right
    assert [right[k] for k in key] == ["1", "2", "3"]
    # public view never leaks the answer
    for q in (mcq, fill, match):
        v = qk.public_view(q); s = str(v)
        assert "correct_index" not in v and "answers" not in v and "answer" not in v
    assert "1" in qk.public_view(match)["right"] and "left" in qk.public_view(match)

def test_fill_typo_tolerance_only_for_long_answers():
    assert qk.fill_ok("recursoin", ["recursion"]) and qk.fill_ok("Recursion.", ["recursion"])
    assert not qk.fill_ok("stack", ["stock"])          # short answers must be exact
    assert qk.fill_ok("the stack", ["Stack"]) and not qk.fill_ok("", ["x"])

def test_clean_item_rejects_bad_input():
    assert qk.clean_item({"prompt": "No blank here at all", "answer": "x"}, "fill") is None
    assert qk.clean_item({"prompt": "The stack is a _____ structure and a stack is useful", "answer": "stack"}, "fill") is None  # leaks answer
    assert qk.clean_item({"prompt": "Two _____ blanks _____ here", "answer": "x"}, "fill") is None
    assert qk.clean_item({"prompt": "Pick the right one", "options": ["a", "a", "b", "c"], "correct_index": 0}, "mcq") is None
    assert qk.clean_item({"prompt": "Pick the right one", "options": ["a", "b"], "correct_index": 5}, "mcq") is None
    assert qk.clean_item({"prompt": "Match these", "pairs": [{"left": "a", "right": "1"}, {"left": "b", "right": "1"}, {"left": "c", "right": "3"}]}, "match") is None
    ok = qk.clean_item({"prompt": "Match these", "pairs": [["a", "1"], ["b", "2"], ["c", "3"]]}, "match"); assert ok and ok["qtype"] == "match"
    f = qk.clean_item({"prompt": "Sorting needs (blank) steps", "answer": "many", "alt_answers": ["lots"]}, "fill"); assert f and f["data"]["answers"] == ["many", "lots"] and "_____" in f["prompt"]

def test_retry_is_fresh_and_targets_weak_concepts():
    first = qg.generate_quiz(LESSONS, {}, per_type=3, use_llm=False, rng=random.Random(11))
    keys = [qk.qkey(q) for q in first]
    again = qg.generate_quiz(LESSONS, {}, per_type=3, use_llm=False, rng=random.Random(12), focus={"greedy_strategy"}, exclude_prompts=keys)
    overlap = len(set(keys) & {qk.qkey(q) for q in again})
    assert overlap <= 3, overlap                       # mostly new questions
    tags = collections.Counter(q["concept_tag"] for q in again)
    # the focused concept is over-represented compared with an unfocused quiz, across many runs
    f_tot = u_tot = 0
    for s in range(60):
        f_tot += sum(1 for q in qg.generate_quiz(LESSONS, {}, per_type=3, use_llm=False, rng=random.Random(s), focus={"greedy_strategy"}) if q["concept_tag"] == "greedy_strategy")
        u_tot += sum(1 for q in qg.generate_quiz(LESSONS, {}, per_type=3, use_llm=False, rng=random.Random(s)) if q["concept_tag"] == "greedy_strategy")
    assert f_tot > u_tot, (f_tot, u_tot)

def test_mastery_drives_difficulty_and_weighting():
    weak = {"merge_sort": 0.1, "binary_search": 0.95, "greedy_strategy": 0.95}
    qs = [q for s in range(40) for q in qg.generate_quiz(LESSONS, weak, per_type=3, use_llm=False, rng=random.Random(s))]
    by = collections.Counter(q["concept_tag"] for q in qs)
    assert by["merge_sort"] > by["binary_search"] and by["merge_sort"] > by["greedy_strategy"], by
    assert all(q["difficulty"] == "easy" for q in qs if q["concept_tag"] == "merge_sort")
    assert all(q["difficulty"] == "hard" for q in qs if q["concept_tag"] == "binary_search")

def test_too_little_content_gives_clear_error():
    try:
        qg.generate_quiz([{"id": 1, "title": "Intro", "content_md": "# Intro\n\nWrite your notes here.", "concept_tags": ["intro"], "flashcards": []}], use_llm=False)
    except qg.QuizGenerationError:
        return
    raise AssertionError("expected QuizGenerationError")

def test_weak_topics_and_snapshot():
    qs = qg.generate_quiz(LESSONS, {}, per_type=3, use_llm=False, rng=random.Random(3))
    for i, q in enumerate(qs): q["id"] = i + 1
    items, correct = qk.score_items(qs, {})
    assert correct == 0 and all(not i["answered"] for i in items)
    snap = qk.build_snapshot({"title": "t"}, items)
    assert snap["weak_topics"] and all(w["pct"] == 0 for w in snap["weak_topics"])
    # answer everything correctly -> nothing weak
    ans = {}
    for q in qs:
        ans[q["id"]] = (q["correct_index"] if q["qtype"] == "mcq" else q["data"]["answers"][0] if q["qtype"] == "fill" else list(q["data"]["answer"]))
    items, correct = qk.score_items(qs, ans)
    assert correct == len(qs) and not qk.weak_topics(items)

def test_plan_counts():
    assert qk.plan_counts(9) == {"mcq": 3, "fill": 3, "match": 3} and qk.plan_counts(10) == {"mcq": 4, "fill": 3, "match": 3}

def test_position_plan_never_repeats():
    for n in range(2, 30):
        for seed in range(40):
            p = qk.position_plan(n, random.Random(seed))
            assert all(a != b for a, b in zip(p, p[1:])), (n, seed, p)
            c = collections.Counter(p); assert max(c.values()) - min(c.values()) <= 2 if n >= 4 else True
