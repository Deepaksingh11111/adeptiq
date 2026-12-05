"""Turn pasted/uploaded syllabus text (plain, numbered, JSON, PDF) into units + topics."""
import io
import json
import re

_BULLET = re.compile(r"^\s*(?:[-*•–]|\d+[.)]|unit\s+[ivx\d]+[:.\-]?|module\s+\d+[:.\-]?|chapter\s+\d+[:.\-]?)\s*", re.I)
_HEAD = re.compile(r"^\s*(?:unit|module|chapter|part)\s+[ivx\d]+\b", re.I)


def extract_pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    return "\n".join((p.extract_text() or "") for p in reader.pages[:60])


def parse_syllabus(text: str, max_units=12):
    """Return [{"title": str, "topics": [str]}].

    Accepts JSON (list of strings/objects or {"units": [...]}), headed outlines
    ("Unit 1: ..."), indented outlines, or a flat list of subjects."""
    text = (text or "").strip()
    if not text:
        return []
    if text[0] in "[{":
        try:
            return _from_json(json.loads(text))[:max_units]
        except (ValueError, TypeError):
            pass
    units, cur = [], None
    has_heads = any(_HEAD.match(ln) for ln in text.splitlines())
    for ln in (l.rstrip() for l in text.splitlines() if l.strip()):
        clean = _BULLET.sub("", ln).strip(" :-\t")
        if not clean:
            continue
        indent = len(ln) - len(ln.lstrip())
        is_head = _HEAD.match(ln) or (not has_heads and indent == 0)
        if is_head or cur is None:
            cur = {"title": clean[:150], "topics": []}
            units.append(cur)
        else:
            cur["topics"].extend(_split_topics(clean))
    return units[:max_units]


def _split_topics(s):
    pattern = r"[;,]\s*" if len(s) > 40 else r";\s*"
    return [p.strip()[:150] for p in re.split(pattern, s) if p.strip()]


def _from_json(obj):
    if isinstance(obj, dict):
        obj = obj.get("units") or obj.get("modules") or obj.get("subjects") or []
    out = []
    for item in obj:
        if isinstance(item, str):
            out.append({"title": item[:150], "topics": []})
        elif isinstance(item, dict):
            title = item.get("title") or item.get("name") or item.get("unit")
            if not title:
                continue
            topics = item.get("topics") or item.get("subtopics") or []
            topics = [t if isinstance(t, str) else str(t.get("title", "")) for t in topics]
            out.append({"title": str(title)[:150], "topics": [t[:150] for t in topics if t]})
    return out
