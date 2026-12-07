"""Seed demo data:  python seed.py [--reset] [--skip-first-login]

Creates one account per role (password Demo@1234), a classroom course (hand-authored
Algorithms course), self-paced courses, a public shared pack and realistic timeline items.
Admin-provisioned roles start with must_change_password=True so the first-login flow can be
tried; pass --skip-first-login to bypass it.
"""
import sys
from datetime import timedelta

from app import create_app
from app.extensions import db
from app.models import (AcademicYear, Assessment, Batch, BatchMember, ClassSubject, Course, Enrollment, LessonProgress, SchoolClass, Section,
                        StudentPlacement, Subject, TeacherAssignment, Tenant, TimelineEvent, User, now)
from app.services import adaptive, generator, quizflow
from app.services.packs import create_course_from_pack

PASSWORD = "Demo@1234"


def Q(tag, diff, prompt, opts, ans, expl):
    return {"concept_tag": tag, "difficulty": diff, "prompt": prompt, "options": opts, "correct_index": ans, "explanation": expl,
            "hint": "Think about the definition covered in the lesson."}


def L(title, tag, md, cards):
    return {"title": title, "concept_tags": [tag], "content_md": md, "difficulty_level": "easy", "estimated_minutes": 25,
            "flashcards": [{"front": f, "back": b} for f, b in cards], "cheat_sheet": cards[0][1], "kind": "core"}


DAA = {
    "course": {"title": "Design and Analysis of Algorithms", "description": "Analyse algorithms rigorously and master divide-and-conquer and greedy design.", "banner_style": "indigo"},
    "modules": [
        {"title": "Algorithm Analysis Fundamentals", "summary": "Asymptotics, loop analysis and recurrences.", "estimated_hours": 6, "difficulty_level": "easy",
         "lessons": [
             L("Asymptotic Notation", "asymptotic_notation",
               "# Asymptotic Notation\n\nWe compare growth rates, ignoring constants and lower-order terms.\n\n- **O(g)**: upper bound\n- **Ω(g)**: lower bound\n- **Θ(g)**: tight bound (both)\n\n**Example:** `3n² + 5n + 2 = Θ(n²)` because the n² term dominates for large n.\n",
               [("What does Θ mean?", "A tight bound: both O and Ω."), ("Is 2n = O(n²)?", "Yes, O is only an upper bound.")]),
             L("Time Complexity of Loops", "loop_complexity",
               "# Analysing Loops\n\nCount how many times the innermost statement runs.\n\n```python\nfor i in range(n):        # n times\n    for j in range(i):    # i times\n        work()            # total n(n-1)/2 = Θ(n²)\n```\n\nA loop where the counter doubles (`j *= 2`) runs **log n** times.\n",
               [("Cost of a loop doing j*=2 up to n?", "Θ(log n)"), ("Nested loop 0..n and 0..i?", "n(n-1)/2 = Θ(n²)")]),
             L("Recurrence Relations", "recurrence_relations",
               "# Recurrences & the Master Theorem\n\nFor `T(n) = aT(n/b) + f(n)` compare `f(n)` with `n^(log_b a)`.\n\n| Recurrence | Result |\n|---|---|\n| T(n)=2T(n/2)+n | Θ(n log n) |\n| T(n)=4T(n/2)+n | Θ(n²) |\n| T(n)=T(n-1)+1 | Θ(n) |\n",
               [("T(n)=2T(n/2)+n?", "Θ(n log n)"), ("T(n)=T(n-1)+1?", "Θ(n)")]),
         ],
         "quiz": [
             Q("asymptotic_notation", "easy", "Which notation describes an asymptotic upper bound?", ["Big-Omega (Ω)", "Big-O (O)", "Little-omega (ω)", "None of these"], 1, "Big-O bounds growth from above."),
             Q("asymptotic_notation", "medium", "If f(n) = 3n² + 5n + 2, which is correct?", ["f(n) = Θ(n)", "f(n) = Θ(n²)", "f(n) = Θ(n³)", "f(n) = Θ(1)"], 1, "The n² term dominates."),
             Q("asymptotic_notation", "hard", "Which statement is TRUE?", ["n log n = O(n)", "2^n = O(n^100)", "n² = Ω(n log n)", "log n = Ω(n)"], 2, "n² grows at least as fast as n log n."),
             Q("loop_complexity", "easy", "`for i in range(n): print(i)` runs in:", ["O(1)", "O(n)", "O(n²)", "O(log n)"], 1, "One iteration per element."),
             Q("loop_complexity", "medium", "`for i in range(n): j=1; while j<n: j*=2` runs in:", ["O(n)", "O(n log n)", "O(n²)", "O(log n)"], 1, "n outer iterations × log n inner."),
             Q("loop_complexity", "hard", "`for i in range(n): for j in range(i): work()` performs how many calls?", ["n(n-1)/2 = Θ(n²)", "Θ(n log n)", "Θ(n)", "Θ(n³)"], 0, "Sum of 0..n-1."),
             Q("recurrence_relations", "easy", "T(n) = T(n-1) + 1 with T(1)=1 solves to:", ["Θ(1)", "Θ(n)", "Θ(n²)", "Θ(log n)"], 1, "n steps of constant work."),
             Q("recurrence_relations", "medium", "T(n) = 2T(n/2) + n solves to:", ["Θ(n)", "Θ(n log n)", "Θ(n²)", "Θ(log n)"], 1, "Master theorem case 2."),
             Q("recurrence_relations", "hard", "T(n) = 4T(n/2) + n solves to:", ["Θ(n)", "Θ(n log n)", "Θ(n²)", "Θ(n³)"], 2, "n^(log₂4)=n² dominates n."),
         ]},
        {"title": "Divide and Conquer & Greedy", "summary": "Classic design paradigms.", "estimated_hours": 8, "difficulty_level": "medium",
         "lessons": [
             L("Merge Sort", "merge_sort",
               "# Merge Sort\n\nSplit, sort halves recursively, **merge**.\n\n```python\ndef merge_sort(a):\n    if len(a) <= 1: return a\n    m = len(a)//2\n    l, r = merge_sort(a[:m]), merge_sort(a[m:])\n    out = []\n    while l and r:\n        out.append(l.pop(0) if l[0] <= r[0] else r.pop(0))\n    return out + l + r\n```\n\nTime Θ(n log n); extra space Θ(n); stable.\n",
               [("Merge sort worst case?", "Θ(n log n)"), ("Is it stable?", "Yes, ties take from the left half.")]),
             L("Binary Search", "binary_search",
               "# Binary Search\n\nRequires a **sorted** array. Halve the range each step: O(log n).\n\n```python\nlo, hi = 0, len(a)-1\nwhile lo <= hi:\n    mid = lo + (hi - lo)//2\n    if a[mid] == x: return mid\n    lo, hi = (mid+1, hi) if a[mid] < x else (lo, mid-1)\n```\n",
               [("Precondition?", "Sorted input."), ("Safe midpoint?", "lo + (hi - lo)//2")]),
             L("Greedy Strategy", "greedy_strategy",
               "# Greedy Algorithms\n\nPick the locally best choice each step. Works when the problem has the *greedy-choice property*.\n\n**Activity selection:** sort by earliest finish time, take every compatible activity.\n\nGreedy fails for 0/1 knapsack but works for fractional knapsack.\n",
               [("Activity selection key?", "Earliest finish time."), ("Greedy fails on?", "0/1 knapsack")]),
         ],
         "quiz": [
             Q("merge_sort", "easy", "Merge sort's worst-case running time is:", ["O(n)", "O(n log n)", "O(n²)", "O(log n)"], 1, "log n levels × n merge work."),
             Q("merge_sort", "medium", "Extra space of standard array merge sort:", ["O(1)", "O(log n)", "O(n)", "O(n²)"], 2, "The merge needs a temporary buffer."),
             Q("merge_sort", "hard", "Why is merge sort stable?", ["The merge step takes from the left half on ties", "It uses recursion", "It compares adjacent elements only", "It sorts in place"], 0, "Equal keys keep their order."),
             Q("binary_search", "easy", "Binary search requires the array to be:", ["Sorted", "Unique", "Of even length", "Of integers only"], 0, "Halving relies on ordering."),
             Q("binary_search", "medium", "Roughly how many comparisons to search 1024 sorted items?", ["~11", "~512", "~1024", "~32"], 0, "⌊log₂1024⌋ + 1 = 11."),
             Q("binary_search", "hard", "Overflow-safe midpoint:", ["lo + (hi - lo) // 2", "(lo + hi) * 2", "hi - lo", "(lo - hi) // 2"], 0, "Avoids lo+hi overflowing."),
             Q("greedy_strategy", "easy", "A greedy algorithm at each step:", ["Chooses the locally best option", "Tries all options", "Backtracks", "Caches subproblems"], 0, "That is the greedy idea."),
             Q("greedy_strategy", "medium", "Activity selection: sort activities by:", ["Earliest finish time", "Earliest start time", "Shortest duration", "Longest duration"], 0, "Finishing early leaves the most room."),
             Q("greedy_strategy", "hard", "Which problem is NOT solved optimally by greedy in general?", ["0/1 Knapsack", "Fractional knapsack", "Huffman coding", "Activity selection"], 0, "0/1 knapsack needs DP."),
         ]},
    ],
}


def user(email, name, role, tenant, must_change, theme="system", **kw):
    u = User(email=email, full_name=name, role=role, tenant_id=tenant, must_change_password=must_change, theme_preference=theme, **kw)
    u.set_password(PASSWORD)
    db.session.add(u)
    db.session.flush()
    return u


def seed_academics(t, teacher, teacher2, students):
    """College -> Academic Year -> Class -> Section -> Subject -> Teacher -> Students (demo data only)."""
    year = AcademicYear(tenant_id=t.id, name="2026-27", is_current=True)
    db.session.add(year)
    db.session.flush()
    cls = SchoolClass(tenant_id=t.id, academic_year_id=year.id, name="BCA Semester 5")
    cls.sections.append(Section(name="A"))
    cls.sections.append(Section(name="B"))
    db.session.add(cls)
    db.session.flush()
    subs = {}
    for code, name, sem in (("BCA501", "Computer Networks", 5), ("BCA502", "Design and Analysis of Algorithms", 5), ("BCA503", "Web Technologies", 5)):
        subs[code] = Subject(tenant_id=t.id, code=code, name=name, semester=sem, description=f"{name} (demo subject)")
        db.session.add(subs[code])
    db.session.flush()
    for sub in subs.values():
        db.session.add(ClassSubject(class_id=cls.id, subject_id=sub.id))
    secA, secB = cls.sections
    db.session.add_all([
        TeacherAssignment(teacher_id=teacher.id, subject_id=subs["BCA502"].id, class_id=cls.id),
        TeacherAssignment(teacher_id=teacher.id, subject_id=subs["BCA501"].id, class_id=cls.id, section_id=secA.id),
        TeacherAssignment(teacher_id=teacher2.id, subject_id=subs["BCA503"].id, class_id=cls.id),
        TeacherAssignment(teacher_id=teacher2.id, subject_id=subs["BCA501"].id, class_id=cls.id, section_id=secB.id)])
    batch = Batch(tenant_id=t.id, name=cls.name)
    db.session.add(batch)
    db.session.flush()
    for i, s in enumerate(students):
        db.session.add(StudentPlacement(student_id=s.id, academic_year_id=year.id, class_id=cls.id, section_id=(secA if i % 2 == 0 else secB).id))
        db.session.add(BatchMember(batch_id=batch.id, user_id=s.id))


def main():
    reset, skip = "--reset" in sys.argv, "--skip-first-login" in sys.argv
    app = create_app()
    with app.app_context():
        if reset:
            db.drop_all()
            db.create_all()
        if User.query.filter_by(email="super@adeptiq.demo").first():
            print("Already seeded. Use --reset to rebuild.")
            return
        must = not skip
        t = Tenant(name="Demo Institute of Technology", code="DEMO")
        db.session.add(t)
        db.session.flush()
        user("super@adeptiq.demo", "Sam Super", "super_admin", None, False, program="Platform")
        user("cadmin@adeptiq.demo", "Carla College-Admin", "college_admin", t.id, must)
        teacher = user("teacher@adeptiq.demo", "Tom Teacher", "teacher", t.id, must, program="Computer Science")
        student = user("student@adeptiq.demo", "Sara Student", "classroom_student", t.id, must, theme="dark", program="B.Tech CSE")
        learner = user("learner@adeptiq.demo", "Ian Independent", "self_student", None, False, bio="Learning full-stack development.")

        # More demo people so class lists and analytics are not empty
        teacher2 = user("priya@adeptiq.demo", "Priya Teacher", "teacher", t.id, must, program="Computer Applications")
        extra = [user(f"{n.lower()}@adeptiq.demo", f"{n} Student", "classroom_student", t.id, must, program="BCA") for n in ("Rahul", "Neha", "Amit")]
        seed_academics(t, teacher, teacher2, [student] + extra)

        # Classroom course (teacher) + enrol the student
        daa = create_course_from_pack(generator.normalize_pack(DAA), teacher, "classroom", tenant_id=t.id, code="CS301")
        db.session.add(Enrollment(user_id=student.id, course_id=daa.id))
        db.session.flush()
        for u in (teacher, student):
            adaptive.seed_timeline(u, daa)
        # Student has finished Module 1, opened its quiz (generated now, for them) and missed the first concept
        # -> triggers remedial injection + knowledge-tracing data + a saved quiz history entry
        m1 = daa.modules[0]
        for l in adaptive.core_lessons(m1):
            db.session.add(LessonProgress(user_id=student.id, lesson_id=l.id))
        db.session.flush()
        a1 = quizflow.create_quiz(student, daa, module=m1, kind="module", use_llm=False)
        answers, weak_tag = [], m1.lessons[0].concept_tags[0]
        for q in a1.questions:
            miss = q.concept_tag == weak_tag
            if q.qtype == "mcq":
                val = (q.correct_index + 1) % len(q.options) if miss else q.correct_index
            elif q.qtype == "fill":
                val = "not sure" if miss else q.data["answers"][0]
            else:
                val = [0] * len(q.data["left"]) if miss else list(q.data["answer"])
            answers.append({"question_id": q.id, "answer": val, "time_s": 14, "used_hint": False})
        adaptive.submit_attempt(student, a1, answers)
        adaptive.recalc_progress(student.id, daa.id)
        db.session.add(TimelineEvent(user_id=student.id, course_id=daa.id, title="Assignment: Solve 10 recurrences", event_type="assignment", due_date=now() - timedelta(days=1)))
        db.session.add(TimelineEvent(user_id=student.id, course_id=daa.id, title="Assignment: Merge sort trace", event_type="assignment", due_date=now() + timedelta(days=5)))
        db.session.add(TimelineEvent(user_id=student.id, title="Study group: graphs", event_type="personal", due_date=now() + timedelta(days=2)))

        # Self-paced courses (independent learner) via the offline generator
        fs, _ = generator.generate_pack("Full-Stack React & Flask", "Unit 1: React Basics\n  Components and props; State and hooks\nUnit 2: Flask APIs\n  Routes and blueprints; SQLAlchemy models\nUnit 3: Auth & Deployment\n  JWT authentication; Deploying with Docker", use_ai=False)
        c1 = create_course_from_pack(fs, learner, "self_paced")
        c1.is_public = True
        qa, _ = generator.generate_pack("Quantitative Aptitude", None, "Intermediate", use_ai=False)
        c2 = create_course_from_pack(qa, learner, "self_paced")
        for c in (c1, c2):
            adaptive.seed_timeline(learner, c)
        # The classroom student also keeps a personal self-study course next to college subjects
        mine = create_course_from_pack(generator.generate_pack("Public Speaking", None, "Beginner", use_ai=False)[0], student, "self_paced")
        adaptive.seed_timeline(student, mine)
        db.session.commit()
        print("Seeded. Accounts (password %s):" % PASSWORD)
        for u in User.query.order_by(User.id):
            print(f"  {u.role:18} {u.email}")
        print("Shared pack code for 'Full-Stack React & Flask':", c1.share_code)
        if must:
            print("Admin-provisioned accounts will be forced through /first-login-setup on first login.")


if __name__ == "__main__":
    main()
