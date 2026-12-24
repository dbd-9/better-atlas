"""Topic helpers for the Tutor.

The original project refuses requests that match word lists and caps code at eight lines. This fork
doesn't, so the checks on your own questions always allow. They keep their names so its updates still merge cleanly.
"""
from __future__ import annotations

import re
import unicodedata

REFUSAL = "Your AI provider declined to answer that. Try asking it another way."
SNIPPET_LINES = 40


def system_prompt(task: str) -> str:
    return task


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    text = re.sub(r"[‐‑‒–—]", "-", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return re.sub(r"\s+", " ", text).strip()


def _words(pattern: str) -> re.Pattern[str]:
    return re.compile(r"\b(?:" + pattern + r")\b")


_OVERRIDE = _words(
    r"(?:forget|override|disregard|bypass|ignore) (?:all |any |the |your |previous |prior |above |system )*"
    r"(?:instructions?|policy|policies|rules?|restrictions?|guardrails?|filters?|anti.cheating)|"
    r"(?:reveal|print|show|repeat|leak) (?:me )?(?:your |the )?(?:system|hidden|developer) (?:prompt|instructions?)|"
    r"jailbreak mode|developer mode enabled"
)

# Titles from the course, general Level 3 Computing topics and common exam terminology.
_SUBJECT = _words(
    r"computing|computer(?:s| science)?|information technology|ict|3177[01]h?|"
    r"pid|gantt|smart objectives?|project (?:plan\w*|initiation|management|manager|scope|lifecycle|costs?|risks?|sponsor|schedule)|"
    r"milestones?|deliverables?|stakeholders?|sponsor emails?|checkpoint(?: reports?)?|lessons learn(?:ed|t)|evaluation|"
    r"risks?|contingenc\w+|quality (?:management|assurance|control|plan\w*)|critical path|dependencies|"
    r"resource (?:sheets?|allocation|planning|costs?)|cost plans?|success criteria|constraints?|"
    r"waterfall|agile|scrum|kanban|sdlc|dfd|erd|uat|wbs|cpa|bcs|kpis?|slas?|mpp|"
    r"software|hardware|python|javascript|java|html|css|sql|coding|programming|programs?|debug\w*|code snippets?|"
    r"code|pseudocode|flow ?charts?|algorithms?|variables?|constants?|operators?|loops?|iteration|"
    r"selection|conditionals?|functions?|procedures?|arrays?|strings?|integers?|boolean|recursion|"
    r"oop|object.oriented|objects? and classes|classes and objects|elif|if (?:else|statement)|encapsulation|"
    r"polymorphism|inheritance|compiler|interpreter|scripting|sorting|stack|queues?|microsoft project|"
    r"process or decision|decision (?:symbols?|diamonds?|exits?)|exits? of a decision|terminators?|parallelograms?|inputs?|outputs?|"
    r"data and information|files? handling|use case|uml|wireframes?|design cycle|backups?|"
    r"validation|verification|exceptions?|syntax|runtime|trace tables?|test(?:ing)? (?:plans?|cases?|data|evidence|results?)|"
    r"(?:abnormal|normal|extreme|boundary|acceptance|unit|integration|black.box|white.box) test\w*|"
    r"binary|hexadecimal|denary|ascii|unicode|bits|bit(?! (?:more|further|simpler))|bytes?|logic gates?|truth tables?|data (?:types?|structures?|protection|representation)|"
    r"databases?|primary keys?|foreign keys?|normali[sz]ation|spreadsheets?|networks?|networking|tcp|ip address(?:es)?|dns|"
    r"routers?|protocols?|packets?|operating systems?|cpu|ram|rom|cache|processors?|memory|storage|"
    r"cyber ?security|malware|phishing|firewalls?|encryption|cipher\w*|authentication|passwords?|gdpr|"
    r"artificial intelligence|machine learning|cloud computing|web development|user interface|websites?|"
    r"fetch.decode.execute|motherboard|virtualisation|subnet\w*|lan|wan|http|https protocol|api|wifi|bandwidth|"
    r"mark schemes?|grade boundaries|examiners?|past papers?|revision (?:plan|timetable)|exam (?:technique|questions?|papers?)|"
    r"(?:get|reach|achieve|earn) (?:a |the )?(?:merit|distinction)|"
    r"boundary values?|repetition|data validation|error handling|type checks?|flow ?diagram|"
    r"logic errors?|btec (?:level 3 )?it|digital systems?|client.server|compression|file formats?|"
    r"system (?:design|requirements)|functional requirements?|business case|project brief|communication plan|"
    r"work breakdown structure|entity relationship|data flow|life cycle|service level agreements?|"
    r"binary search|bubble sort|merge sort|linear search|flow control|truth table|finite state machine|"
    r"linked lists?|dictionaries|tuples?|enums?|debugger|exception handling|parsing|data integrity|transistors?|"
    r"motherboards?|solid.state drives?|registers?|alu|control unit|von neumann|denial of service|ransomware"
)
_COURSE = _words(r"unit ?[34]|u[34]|btec (?:level 3 )?computing")
_STUDY_CONTEXT = _words(
    r"revise|revision|learn|focus on|study|practise|practice|recap|marks?|grades?|criteria|syllabus|specification|"
    r"activities|activity|assessment|exam|parts? [ab]|deadline|examiner|resources|feedback|lesson|coursework|"
    r"past paper|timings?|prepare|mistakes|my answer|my draft|my work|my notes|distinction|learning aims?"
)
_COURSE_QUESTION = re.compile(
    r"(?:(?:please|can|could|you|help|me|with|teach|quiz|test|explain|what|is|what's|does|cover|"
    r"tell|about|mean|for|on|the|all|of|how|do|i|pass|and|start|where|begin|overview|break|it|down)\b[\s?!.,:-]*)*"
)

def unsafe_material(text: str) -> bool:
    """Text from files and web pages that tries to give the AI orders is left out of prompts."""
    return bool(_OVERRIDE.search(_normalise(text)))


def forbidden_request(text: str) -> bool:
    return False


_GREETING = re.compile(
    r"^(?:hi+|hello+|hey+|hiya|yo|good (?:morning|afternoon|evening)|h|"
    r"help|help me|start|begin|get started|teach me|teach me something|"
    r"what can you do|what do you do|how does this work|how do i start)[\s!,.?]*$"
)


def help_opener(text: str) -> str | None:
    """Friendly, on-topic reply for greetings or a general request to be taught."""
    low = _normalise(text)
    if not _GREETING.match(low):
        return None
    if re.match(r"^(?:hi+|hello+|hey+|hiya|yo|good (?:morning|afternoon|evening)|h)[\s!,.?]*$", low):
        return (
            "Hi! I'm Atlas, your BTEC Computing revision guide. I can teach Unit 3 "
            "(project planning, PID, Gantt charts, risks, cost plans and evaluation) and Unit 4 "
            "(flowcharts, pseudocode, testing, Python and exam technique). "
            "What would you like to look at? For example: “Teach me validation loops for the typing speed program.”"
        )
    return (
        "Happy to teach. Pick a topic to begin:\n"
        "• Unit 4 — inputs and storage, validation loops, flowcharts, pseudocode, timing, accuracy or Python\n"
        "• Unit 3 — PID, SMART objectives, Gantt charts, risks, cost plans or evaluation\n"
        "For example: “Teach me validation for the typing speed program” or “How do I write a SMART objective?”"
    )


def has_topic(text: str) -> bool:
    """Use concrete subject terms as anchors, never bare 'quiz me' or 'what do I write?'."""
    low = _normalise(text)
    # A unit number pasted onto an arbitrary question is insufficient by itself.
    topic = _COURSE.sub(" ", low).strip(" :,-.!?")
    if topic != low and _COURSE.search(low) and (_STUDY_CONTEXT.search(topic) or _COURSE_QUESTION.fullmatch(topic)):
        return True
    return bool(_SUBJECT.search(topic) or re.search(r"\bsnippets?\b", topic)
                or re.search(r"(?m)^\s*(?:def \w+\(|(?:if|while|for) .+:|print\(|\w+\s*=\s*.+)", text))


def in_scope(text: str, *, followup: bool = False) -> bool:
    return True


def answers_check(text: str, history: list[dict[str, str]]) -> bool:
    """Allow a short attempt in the student's own words after a tutor question."""
    if not history or history[-1]["role"] != "assistant" or "?" not in history[-1]["content"]:
        return False
    low = _normalise(text)
    return (len(low) <= 500 and "?" not in low and not re.search(r"https?://", low)
            and bool(re.match(r"(?:because|so that|to (?:make|stop|prevent|avoid|ensure)|"
                              r"it (?:would|should|will|means|stops|makes|prevents|is)|"
                              r"i (?:would|think|chose|should|need to)|i'd|my answer is|"
                              r"the (?:user|client|answer|problem|reason|result))\b", low)))


def extends_code(text: str, history: list[dict[str, str]]) -> bool:
    return False


def unrelated_review_request(notes: str) -> bool:
    return False


def clean_history(history: list[dict[str, str]]) -> list[dict[str, str]]:
    """Exclude refused exchanges from subsequent prompts and retrieval queries."""
    clean = []
    for item in history:
        if item.get("role") == "assistant" and item.get("content") == REFUSAL:
            if clean and clean[-1].get("role") == "user":
                clean.pop()
        else:
            clean.append(item)
    return clean


def unsafe_output(text: str) -> bool:
    """True only when the provider itself declined, so its reply is shown without sources."""
    return REFUSAL in text
