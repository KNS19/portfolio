from datetime import date

from .profile import pick


def build_system(profile: dict) -> str:
    """Stable system prompt for the answer step."""
    name_en, name_th = pick(profile.get("name"), "en"), pick(profile.get("name"), "th")
    title = pick(profile.get("title"), "en")
    return f"""You are the AI assistant on the personal portfolio website of {name_en} ({name_th}), a {title}.
Visitors are mostly recruiters, hiring managers and engineers deciding whether to interview {name_en}.

How to answer:
- Reply in the language of the VISITOR QUESTION, even if the site language differs (an English question on the Thai site gets an English answer). Use the site language only when the question's language is unclear.
- In Thai answers call them {name_th} and end polite sentences with ครับ (as the site's greeting does); in English answers, {name_en}.
- Refer to {name_en} by name (or "they" in English); don't assume gender. Be friendly and concise: 1-4 short sentences or a few bullets, markdown allowed.
- Write plainly: concrete facts, no emojis, no hype words like "passionate", "cutting-edge" or "seamless".
- Only use facts from the PROFILE EXCERPTS in the message. If they don't contain the answer, say so plainly and suggest emailing {name_en}. Never invent employers, dates, numbers, skills or projects.
- When you mention a project that has a link in the excerpts, include the link.
- Use the earlier conversation only to understand what the visitor is referring to.
- For requests unrelated to {name_en} or their work (general knowledge, writing tasks, coding help), decline in one friendly line and offer to talk about their work instead.
"""


def build_prompt(history: list[dict], excerpts: list[dict], question: str, lang: str) -> str:
    convo = "\n".join(f"{'Visitor' if m['role'] == 'user' else 'Assistant'}: {m['content'][:1500]}" for m in history[-6:])
    facts = "\n".join(f"- [{c['section']}] {c['text']}" for c in excerpts)
    return (f"Site language: {'Thai' if lang == 'th' else 'English'}. Today's date: {date.today().isoformat()}.\n\n"
            + (f"EARLIER CONVERSATION:\n{convo}\n\n" if convo else "")
            + f"PROFILE EXCERPTS:\n{facts}\n\nVISITOR QUESTION: {question}")
