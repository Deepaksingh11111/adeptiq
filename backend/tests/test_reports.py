import random

from app.services import quizgen as qg, quizkit as qk, reports as rp
from test_quiz_logic import LESSONS
def ctx():
    qs = qg.generate_quiz(LESSONS, {}, per_type=3, use_llm=False, rng=random.Random(4))
    for i,q in enumerate(qs): q["id"]=i+1
    ans = {q["id"]: (q["correct_index"] if q["qtype"]=="mcq" else None) for q in qs}
    items,c = qk.score_items(qs, ans)
    snap = qk.build_snapshot({}, items)
    items[0]["explanation"] = "Smart quotes \u2019 and dash \u2014 and Hindi \u0928\u092e\u0938\u094d\u0924\u0947 <b>&"
    return {"title":"Algorithms \u2014 Quiz","subtitle":"DAA","participant":"Asha","email":"a@x.io","submitted_at":"2026-01-02T10:00:00","score_pct":100*c/len(qs),"correct":c,"total":len(qs),"answered":sum(i["answered"] for i in items),"time_s":125,"weak_topics":snap["weak_topics"],"items":items}
def test_pdf():
    b,mime,name = rp.render(ctx(),"pdf"); assert b[:5]==b"%PDF-" and mime=="application/pdf" and name.endswith(".pdf"), name


def test_html():
    b,mime,name = rp.render(ctx(),"html"); t=b.decode()
    assert "<b>&" not in t and "&lt;b&gt;" in t and "Question 1" in t and name.endswith(".html")
