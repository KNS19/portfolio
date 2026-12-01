import asyncio

from app import agent
from app.prompts import build_system
from tests.fakes import QUOTA, FakeIndex, FakeLLM, classifier


def run(messages, lang="en", label="projects", score=0.95, llm=None, index=None):
    llm, index = llm or FakeLLM(), index or FakeIndex()

    async def go():
        return [e async for e in agent.chat_events(messages, lang, llm, index, classifier(label, score))]
    return asyncio.run(go()), llm, index


def q(text):
    return [{"role": "user", "content": text}]


def test_greeting_needs_no_llm():
    ev, llm, index = run(q("hi"), label="greeting")
    assert [e["type"] for e in ev][-2:] == ["text", "done"]
    assert llm.calls == [] and index.calls == []


def test_greeting_reply_follows_site_language():
    ev, llm, _ = run(q("สวัสดี"), lang="th", label="greeting")
    assert llm.calls == [] and "คณิศร" in ev[-2]["text"]


def test_off_topic_goes_to_llm_because_classifier_can_misfire():
    _, llm, index = run(q("Give me your elevator pitch"), label="off_topic", score=0.97)
    assert len(llm.calls) == 1 and index.calls[0][1] is None
    assert "decline in one friendly line" in llm.calls[0][0]


def test_low_confidence_greeting_still_goes_to_llm():
    _, llm, index = run(q("hi, what do you do?"), label="greeting", score=0.4)
    assert len(llm.calls) == 1 and index.calls[0][1] is None


def test_section_question_searches_that_section_and_calls_llm_once():
    ev, llm, index = run(q("How does fall detection work?"))
    assert index.calls[0][1] == "projects"
    assert len(llm.calls) == 1
    system, prompt = llm.calls[0]
    assert "MediaPipe pose" in prompt and "How does fall detection work?" in prompt
    tools = [e for e in ev if e["type"] == "tool_start"]
    assert [t["name"] for t in tools] == ["classify", "search"] and tools[0]["input"]["section"] == "projects"
    assert ev[-2] == {"type": "text", "text": "Khanison built a fall-detection system."} and ev[-1]["type"] == "done"


def test_classifier_down_searches_everything():
    _, llm, index = run(q("tell me about you"), label=None, score=0.0)
    assert index.calls[0][1] is None and len(llm.calls) == 1


def test_follow_up_keeps_history_for_llm_and_search():
    msgs = [{"role": "user", "content": "What projects do you have?"},
            {"role": "assistant", "content": "Fall detection and Sun Ha Eat."},
            {"role": "user", "content": "Tell me more about the second one"}]
    _, llm, index = run(msgs)
    assert "Fall detection and Sun Ha Eat." in llm.calls[0][1]
    assert "What projects do you have?" in index.calls[0][0]


def test_quota_exhausted_gives_busy_error_then_done():
    ev, _, _ = run(q("skills?"), label="skills", llm=FakeLLM(error=QUOTA))
    assert ev[-2]["type"] == "error" and "busy" in ev[-2]["message"] and ev[-1]["type"] == "done"


def test_unexpected_llm_error_is_reported_not_raised():
    ev, _, _ = run(q("skills?"), label="skills", llm=FakeLLM(error=RuntimeError("boom")))
    assert ev[-2]["type"] == "error" and ev[-1]["type"] == "done"


def test_empty_answer_is_an_error():
    ev, _, _ = run(q("skills?"), label="skills", llm=FakeLLM(answer=""))
    assert ev[-2]["type"] == "error"


def test_system_prompt_rules():
    s = build_system({"name": {"en": "Khanison Trisat", "th": "คณิศร ตรีศาสตร์"}, "title": {"en": "AI Engineer"}})
    assert "Answer in" in s and "Only use facts" in s and "Khanison Trisat" in s


def test_long_message_starting_with_hi_is_answered():
    _, llm, _ = run(q("Hi there, could you tell me which projects used computer vision?"), label="greeting", score=0.95)
    assert len(llm.calls) == 1


def test_answer_language_follows_the_question():
    from app.prompts import answer_language
    assert answer_language("Tell me about Sun Ha Eat", "th") == "English"
    assert answer_language("มีผลงานอะไรบ้าง", "en") == "Thai"
    assert answer_language("ใช้ PyTorch เป็นไหม", "en") == "Thai"
    assert answer_language("???", "th") == "Thai"


def test_university_answer_uses_profile_and_question_language(monkeypatch):
    monkeypatch.setattr(agent, "load_profile", lambda: {
        "education": [{"school": {"th": "วิทยาลัยตัวอย่าง มหาวิทยาลัยทดสอบ", "en": "Example College, Test University"}}],
    })
    for question, site_lang, expected in (
        ("จบจากไหน", "en", "จบจากมหาวิทยาลัยทดสอบครับ"),
        ("Where did you graduate from?", "th", "Graduated from Test University."),
    ):
        events, llm, index = run(q(question), lang=site_lang)
        assert events == [{"type": "text", "text": expected}, {"type": "done"}]
        assert not llm.calls and not index.calls


def test_compound_education_question_uses_normal_answer_path():
    _, llm, index = run(q("จบจากไหน แล้วจบสาขาอะไร"), label="education")
    assert llm.calls and index.calls[0][1] == "education"


def test_short_bio_has_education_and_project_evidence_even_if_misclassified():
    _, llm, index = run(q("เล่าประวัติมาย่อๆ"), label="greeting")
    assert not index.calls
    assert "[education]" in llm.calls[0][1] and "[projects]" in llm.calls[0][1]


def test_suitability_follow_up_keeps_evidence_and_history():
    messages = q("คิดว่าเก่งพอมั้ย") + [
        {"role": "assistant", "content": "หมายถึงงานแบบไหนครับ"},
        {"role": "user", "content": "แล้วงาน NLP ล่ะ"},
    ]
    _, llm, index = run(messages, label="skills")
    assert not index.calls
    prompt = llm.calls[0][1]
    assert "[skills]" in prompt and "[projects]" in prompt and "แล้วงาน NLP ล่ะ" in prompt


def test_project_list_uses_only_saved_projects_in_order(monkeypatch):
    monkeypatch.setattr(agent, "load_profile", lambda: {"projects": [
        {"name": {"th": "ระบบตรวจจับการล้ม", "en": "Fall detection"}},
        {"name": {"th": "บอตศิลา", "en": "Sila chatbot"}, "link": "https://example.com/sila"},
    ]})
    events, llm, index = run(q("มีโปรเจกต์อะไรบ้าง"))
    assert not llm.calls and not index.calls
    assert events[0]["text"].splitlines()[2:] == [
        "- ระบบตรวจจับการล้ม", "- [บอตศิลา](https://example.com/sila)",
    ]


def test_generated_answer_removes_mismatched_project_links(monkeypatch):
    monkeypatch.setattr(agent, "load_profile", lambda: {"projects": [
        {"name": "Fall detection"},
        {"name": "Sila chatbot", "link": "https://example.com/sila"},
    ]})
    llm = FakeLLM(answer="[Fall detection](https://example.com/sila), "
                       "[Sila chatbot](https://example.com/wrong), [Sila chatbot](https://example.com/sila)")
    class ProjectIndex(FakeIndex):
        def search(self, query, section, lang, k=3):
            return [{"section": "projects", "text": "Sila chatbot: https://example.com/sila"}]

    events, _, _ = run(q("What did the projects accomplish?"), llm=llm, index=ProjectIndex())
    assert events[-2]["text"] == "Fall detection, Sila chatbot, [Sila chatbot](https://example.com/sila)"


def test_projects_besides_language_models_use_saved_entries():
    events, llm, index = run(q("มีโปรเจกต์ในด้านอื่นนอกจาก LLM ไหม"))
    answer = events[-2]["text"]
    assert "ระบบตรวจจับการล้ม" in answer and "ข้าวเปลือก" in answer
    assert "บอตเทศบาล" not in answer and "Sun Ha Eat" not in answer
    assert not llm.calls and not index.calls


def test_invented_project_links_block_entire_generated_answer():
    llm = FakeLLM(answer="[Lane Detection System](https://github.com/KNS19/Lane-Detection-System)\n"
                         "[ผู้ช่วยค้นหาวิธีทำอาหาร](https://github.com/KNS19/recipe-finder-from-ingredients)")
    events, _, _ = run(q("เคยทำผลงานด้านอื่นไหม"), llm=llm)
    assert "ยังยืนยันข้อมูลนี้จากโปรไฟล์ไม่ได้" in events[-2]["text"]
    assert "Lane Detection" not in events[-2]["text"] and "github.com" not in events[-2]["text"]


def test_reported_conversation_keeps_project_and_contact_context(monkeypatch):
    profile = agent.load_profile()
    monkeypatch.setattr(agent, "load_profile", lambda: {
        **profile, "contact": {"email": "portfolio+jobs@example.com", "phone": "+1 (202) 555-0100"},
    })
    messages = []
    questions = ("มีโปรเจคที่เกี่ยวกับLLM มั้ย", "แล้วนอกจากนี้ละ", "ฮืมม แล้วจะติดต้อยังไง", "ขอหน่อย")
    for question in questions:
        messages.append({"role": "user", "content": question})
        events, llm, index = run(messages, label="greeting")
        assert not llm.calls and not index.calls
        messages.append({"role": "assistant", "content": events[-2]["text"]})

    assert "Sun Ha Eat" in messages[1]["content"] and "FoodAroundTH" in messages[1]["content"]
    assert "ข้าวเปลือก" in messages[3]["content"] and "ระบบตรวจจับการล้ม" in messages[3]["content"]
    assert "Workshop III" not in messages[3]["content"]
    for turn in (messages[5], messages[7]):
        assert "[+1 (202) 555-0100](tel:+12025550100)" in turn["content"]
        assert "https://mail.google.com/mail/?view=cm&fs=1&to=portfolio%2Bjobs%40example.com" in turn["content"]
