"""Chat pipeline: intent classifier -> retrieval within that section -> one Gemini call."""
import asyncio
import logging
import re
from typing import AsyncIterator

from .llm import QuotaExhausted
from .profile import SECTIONS, load_profile, pick
from .prompts import answer_language, build_prompt, build_system
from .retrieval import chunks

log = logging.getLogger(__name__)
CONFIDENT = 0.6
UNIVERSITY_QUESTION = re.compile(
    r"(?:เรียน)?จบ(?:การศึกษา)?(?:มาจาก|จาก|ที่)?(?:ที่ไหน|ไหน|มหาวิทยาลัยอะไร)(?:ครับ|คะ|ค่ะ)?"
    r"|where did (?:you|khanison|they) graduate from|what university did (?:you|khanison|they) attend",
    re.IGNORECASE,
)
BIO_QUESTION = re.compile(r"เล่าประวัติ|แนะนำตัว|ประวัติ(?:สั้น|ย่อ)|tell me about yourself|brief (?:bio|background)", re.IGNORECASE)
FIT_QUESTION = re.compile(r"เก่งพอ|เหมาะกับงาน|เหมาะกับตำแหน่ง|good enough|good fit|qualified for|fit for", re.IGNORECASE)
FOLLOW_UP = re.compile(r"^(?:แล้ว|ส่วน|what about\b|how about\b|and\b)", re.IGNORECASE)
PROJECT_LIST_QUESTION = re.compile(
    r"(?:คุณ)?(?:มี|เคยทำ|ทำ)?(?:โปรเจ[กค]ต์?|โครงการ|ผลงาน)(?:อะไรบ้าง|อะไร|ไหนบ้าง|บ้าง)(?:ครับ|คะ|ค่ะ)?"
    r"|(?:list (?:your |the )?projects|what projects (?:do you have|have you (?:built|done)))",
    re.IGNORECASE,
)
MARKDOWN_LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")
NON_LANGUAGE_PROJECTS = re.compile(
    r"(?:ผลงาน|โปรเจ[กค]ต์?|โครงการ|projects?).{0,50}(?:นอก(?:เหนือ)?จาก|ที่ไม่(?:ใช้|เกี่ยวกับ)|besides|other than|without)\s*(?:งานด้าน\s*)?(?:llms?|rag)\b"
    r"|(?:นอก(?:เหนือ)?จาก|besides|other than)\s*(?:llms?|rag)\b.{0,50}(?:ผลงาน|โปรเจ[กค]ต์?|โครงการ|projects?)",
    re.IGNORECASE,
)
LANGUAGE_MODEL_TAG = re.compile(r"\b(?:llms?|rag|gemini|chatbot)\b", re.IGNORECASE)
URL = re.compile(r"https?://[^\s<>\"')\]，。]+")

ERRORS = {
    "config": {"en": "AI is not configured yet.", "th": "ยังไม่ได้ตั้งค่า AI"},
    "busy": {"en": "AI is busy right now, please try again shortly.", "th": "ตอนนี้ AI ยุ่งอยู่ ลองใหม่อีกสักครู่นะครับ"},
    "down": {"en": "AI is temporarily unavailable, please try again.", "th": "AI ใช้งานไม่ได้ชั่วคราว ลองใหม่อีกครั้งนะครับ"},
}


def _err(key: str, lang: str) -> dict:
    return {"type": "error", "message": ERRORS[key][lang]}


def _greeting(lang: str) -> str:
    name = pick(load_profile().get("name"), lang).split()[0]
    return {"en": f"Hi! Ask me anything about {name}'s projects, skills, experience or how to get in touch.",
            "th": f"สวัสดีครับ ถามเรื่องผลงาน ทักษะ ประสบการณ์ หรือช่องทางติดต่อของ{name}ได้เลยครับ"}[lang]


async def chat_events(messages: list[dict], lang: str, llm, index, classify) -> AsyncIterator[dict]:
    question = messages[-1]["content"]
    profile = load_profile()
    reply_lang = "th" if answer_language(question, lang) == "Thai" else "en"
    direct_question = question.strip().rstrip("?？").strip()
    non_language_projects = NON_LANGUAGE_PROJECTS.search(direct_question)
    if PROJECT_LIST_QUESTION.fullmatch(direct_question) or non_language_projects:
        projects = []
        for project in profile.get("projects") or []:
            if non_language_projects and any(LANGUAGE_MODEL_TAG.search(tag) for tag in project.get("tech") or []):
                continue
            name = pick(project.get("name"), reply_lang)
            link = project.get("link")
            if name:
                projects.append(f"- [{name}]({link})" if link else f"- {name}")
        opening = "ผลงานในโปรไฟล์มีดังนี้ครับ" if reply_lang == "th" else "Here are the projects in the portfolio."
        missing = "ยังไม่มีรายการผลงานในโปรไฟล์ครับ" if reply_lang == "th" else "The portfolio has no project entries yet."
        if non_language_projects:
            opening = "ผลงานด้านอื่นที่ระบุไว้ในโปรไฟล์มีดังนี้ครับ" if reply_lang == "th" else "Here are the other projects listed in the portfolio."
            missing = "ยังไม่พบผลงานด้านอื่นในโปรไฟล์ครับ" if reply_lang == "th" else "The portfolio does not list other projects."
        yield {"type": "text", "text": opening + "\n\n" + "\n".join(projects) if projects else missing}
        yield {"type": "done"}
        return
    if UNIVERSITY_QUESTION.fullmatch(direct_question):
        education = profile.get("education") or []
        if len(education) == 1:
            school = pick(education[0].get("school"), reply_lang)
            university = re.search(r"มหาวิทยาลัย.+$", school) if reply_lang == "th" else re.search(r"[^,]*University$", school)
            if university:
                name = university.group().strip()
                yield {"type": "text", "text": f"จบจาก{name}ครับ" if reply_lang == "th" else f"Graduated from {name}."}
                yield {"type": "done"}
                return

    label, score = await classify(question)
    sure = label is not None and score >= CONFIDENT
    prev = [m["content"] for m in messages[:-1] if m["role"] == "user"][-1:]
    bio = BIO_QUESTION.search(question)
    fit = FIT_QUESTION.search(question) or (
        prev and FOLLOW_UP.match(question.strip()) and FIT_QUESTION.search(prev[0])
    )
    yield {"type": "tool_start", "name": "classify", "input": {"section": label if sure else ""}}
    yield {"type": "tool_end", "name": "classify"}
    # only greetings get a canned reply: off_topic misfires on real questions ("elevator pitch"), so Gemini decides
    if sure and label == "greeting" and len(question) <= 40 and not (bio or fit):
        yield {"type": "text", "text": _greeting(lang)}
        yield {"type": "done"}
        return

    section = label if sure and label in SECTIONS else None
    # include the previous visitor turn so follow-ups ("the second one") still retrieve the right chunks
    query = " ".join(prev + [question])
    if bio:
        section = None
        coverage = {"about", "education", "experience", "projects"}
    elif fit:
        section = None
        coverage = {"skills", "experience", "projects"}
    else:
        coverage = set()
    yield {"type": "tool_start", "name": "search", "input": {"section": section or "all"}}
    try:
        # a known section is small (<=6 chunks): send all of it so "list your projects" sees every project
        hits = ([item for item in chunks(profile, reply_lang) if item["section"] in coverage]
                if coverage else await asyncio.to_thread(index.search, query, section, reply_lang, 6 if section else 4))
        yield {"type": "tool_end", "name": "search"}
        answer = await asyncio.to_thread(llm.generate, build_system(profile),
                                         build_prompt(messages[:-1], hits, question, lang))
        project_names = set()
        project_links = {}
        for project in profile.get("projects") or []:
            names = {pick(project.get("name"), locale).casefold() for locale in ("th", "en")}
            project_names.update(names)
            if project.get("link"):
                project_links.setdefault(project["link"], set()).update(names)

        def check_project_link(match):
            name, url = match[1].strip().casefold(), match[2]
            if (name in project_names or url in project_links) and name not in project_links.get(url, ()):
                return match[1]
            return match[0]

        if answer:
            answer = MARKDOWN_LINK.sub(check_project_link, answer)
            source_urls = {url.rstrip(".,;") for hit in hits for url in URL.findall(hit["text"])}
            answer_urls = {url.rstrip(".,;") for url in URL.findall(answer)}
            if answer_urls - source_urls:
                answer = ("ยังยืนยันข้อมูลนี้จากโปรไฟล์ไม่ได้ครับ ลองถามถึงประเภทผลงานที่สนใจได้ครับ"
                          if reply_lang == "th" else
                          "I couldn't verify that from the portfolio. You can ask about a specific type of project.")
    except QuotaExhausted:
        answer, err = "", "busy"
    except Exception:
        log.exception("chat failed")
        answer, err = "", "down"
    else:
        err = "down"
    yield {"type": "text", "text": answer} if answer else _err(err, lang)
    yield {"type": "done"}
