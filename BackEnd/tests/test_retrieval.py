from app.retrieval import Index, chunks

PROFILE = {
    "about": {"en": "AI graduate from KKU.", "th": "จบ AI มข."},
    "skills": [{"group": {"en": "ML", "th": "ML"}, "items": ["PyTorch"]},
               {"group": {"en": "Web", "th": "เว็บ"}, "items": ["React"]}],
    "experience": [{"role": {"en": "TA"}, "company": {"en": "KKU"}}],
    "education": [{"degree": {"en": "BSc AI"}, "school": {"en": "KKU"}}],
    "projects": [{"name": {"en": "Fall detection"}, "description": {"en": "MediaPipe pose"}},
                 {"name": {"en": "Sun Ha Eat"}, "description": {"en": "LINE food bot"}}],
    "contact": {"email": "a@b.c"},
}


def test_one_chunk_per_item():
    secs = [c["section"] for c in chunks(PROFILE, "en")]
    assert secs.count("projects") == 2 and secs.count("skills") == 2
    assert {"about", "experience", "education", "contact"} <= set(secs)
    assert any("Sun Ha Eat" in c["text"] for c in chunks(PROFILE, "en"))


def fake_embed(calls):
    # one dimension per keyword, so cosine picks the chunk that shares the word
    words = ["pytorch", "react", "mediapipe", "line", "kku", "email"]

    def embed(texts, query=False):
        calls.append((len(texts), query))
        return [[1.0 if w in t.lower() else 0.0 for w in words] + [0.01] for t in texts]
    return embed


def test_search_stays_in_section_and_ranks():
    idx = Index(fake_embed([]), PROFILE)
    hits = idx.search("the LINE bot", "projects", "en", k=1)
    assert [h["section"] for h in hits] == ["projects"] and "Sun Ha Eat" in hits[0]["text"]


def test_weak_section_match_falls_back_to_all():
    idx = Index(fake_embed([]), PROFILE)
    hits = idx.search("PyTorch", "contact", "en", k=1)
    assert hits[0]["section"] == "skills"


def test_no_section_searches_all_and_caps_k():
    idx = Index(fake_embed([]), PROFILE)
    assert len(idx.search("kku", None, "en", k=3)) == 3


def test_documents_embedded_once_per_language():
    calls = []
    idx = Index(fake_embed(calls), PROFILE)
    idx.search("a", None, "en"); idx.search("b", "skills", "en")
    doc_calls = [c for c in calls if not c[1]]
    assert len(doc_calls) == 1
    idx.search("c", None, "th")
    assert len([c for c in calls if not c[1]]) == 2


def test_empty_fields_are_dropped():
    prof = {"projects": [{"name": {"en": "Fall detection"}, "link": "", "repo": []}]}
    [c] = chunks(prof, "en")
    assert "link" not in c["text"] and "repo" not in c["text"]


def test_project_details_reach_chat_search():
    from app.profile import load_profile
    from app.retrieval import chunks
    text = " ".join(c["text"] for c in chunks(load_profile(), "en") if c["section"] == "projects")
    assert "MediaPipe Pose finds body keypoints" in text and "Challenges" not in text
