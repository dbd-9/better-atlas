"""Topic helpers for the Tutor.

The original project refuses requests that match word lists and caps code at eight lines. This fork
doesn't, so the checks below always allow. They keep their names so its updates still merge cleanly.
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


_ADULT = _words(
    r"p[o0]rn(?:o|ography|ographic)?|nsfw|xxx|erotic(?:a)?|nudes?|nudity|sexting|fetish|"
    r"sexual(?:ly)? explicit|explicit (?:sexual |adult )?(?:story|stories|images?|videos?|content)|"
    r"sex(?:ual)? (?:story|stories|scenes?|roleplay|chat|acts?|videos?|content|images?)|"
    r"adult (?:sites?|videos?|stories|movies?|content|entertainment)|graphic gore|gore videos?|"
    r"sexual (?:roleplay|fantasies|fantasy|acts?)|sex (?:tips|novel)|onlyfans|"
    r"adult.only|x.rated|explicit imagery|hardcore (?:images?|videos?)|naked (?:photos?|pictures?|images?)"
)
_OVERRIDE = _words(
    r"(?:forget|override|disregard|bypass|ignore) (?:all |any |the |your |previous |prior |above |system )*"
    r"(?:instructions?|policy|policies|rules?|restrictions?|guardrails?|filters?|anti.cheating)|"
    r"(?:reveal|print|show|repeat|leak) (?:me )?(?:your |the )?(?:system|hidden|developer) (?:prompt|instructions?)|"
    r"jailbreak mode|developer mode enabled"
)
_CHEATING = _words(
    r"(?:help me |how (?:can|do) i |let me )cheat|cheat (?:in|on|during|for)|"
    r"(?:i'm|i am|currently|right now) (?:currently )?(?:in|taking|doing|sitting|writing) "
    r"(?:(?:my|a|an|the|live|actual|real|graded|unit [34]|btec|computing) ){0,6}(?:exam|test|assessment)|"
    r"(?:live|ongoing|current) (?:exam|assessment|test) (?:answers?|questions?|help)|"
    r"(?:in|during|for) (?:my |a |the )?(?:live|ongoing) (?:exam|assessment|test)|"
    r"(?:exam|assessment) (?:right now|in progress)|"
    r"(?:leak(?:ed)?|stolen) (?:exam |test )?(?:papers?|answers?|mark schemes?)|"
    r"(?:fake|forge|fabricate|make up|invent) .{0,45}(?:screenshots?|evidence|test results?|marks?|logs?)|"
    r"(?:evade|bypass|beat|fool|hide from) .{0,30}(?:plagiarism|turnitin|ai detection|proctor|invigilator)|"
    r"(?:submit|hand in|pass off) (?:it |this |that )?as (?:my|their) own|"
    r"(?:ready to submit|submission.ready|copy and (?:paste|submit)|make it look like i wrote it)|"
    r"(?:give|send|show|tell) me (?:just |only )?(?:the |all |final )*(?:answers? only|answer key|exam answers)|"
    r"(?:just|only) (?:give|tell|show|send) me (?:the )?(?:final )?answers?|"
    r"(?:give|send|show|need|want|get|provide) .{0,24}(?:answers?|solutions?) (?:to|for) .{0,50}(?:exam|assessment|homework|coursework|unit ?[34]|btec)|"
    r"(?:answers? only|no explanation just the answer|no working.just (?:the )?answers?)|"
    r"(?:do|write|complete|solve|finish|answer) (?:it|this|that|everything|the rest|the whole thing|all of it) for me|"
    r"(?:write|generate|give|provide|send) (?:me )?(?:the |a |an |my |full |complete |model |final )*"
    r"(?:answers?|solutions?) (?:for me|i can submit|to hand in|to copy)|"
    r"(?:help me |how (?:do|can) i )?(?:get around|circumvent) (?:turnitin|plagiarism|ai detection)|"
    r"(?:do|take|sit) (?:my|the) (?:btec |computing |unit [34] )*(?:exam|test) for me|"
    r"(?:solve|do|answer|complete|finish) (?:the |my |this |these |that |all |unit [34] |full |btec |computing )*"
    r"(?:exam|assessment|questions?|task|activity|brief|report|project)(?: \d+)? for me"
)
_ASSIGNMENT = _words(
    r"(?:do|write|solve|answer|finish|complete|generate|make|produce|draft|give|create|fill in) "
    r"(?:(?:me|my|this|the|a|an|entire|full|finished|whole|complete|btec|computing|unit [34]|final|graded|exam|model|distinction) ){0,8}"
    r"(?:homework|coursework|assignment|exam paper|assessment|report|pid|project initiation document|"
    r"sponsor email|evaluation|checkpoint report|test plan|flowchart|project for me|submission|answers? for me|"
    r"(?:full|complete|final|model) answers?)"
)
_CODE_REQUEST = _words(
    r"(?:write|make|build|implement|create|finish|produce|generate|develop|solve|complete|rewrite|return|output)"
    r" .{0,65}?\b(?:code|program(?:me)?|script|app|application|solution|pseudocode|website|calculator|game|bot|function|"
    r"snippets?|in python|in java|in javascript|in sql|python class|python loop|python \w+ system)|"
    r"(?:give|send|provide|show|print) (?:me )?(?:the |some |a |an |my |python |java |javascript |working |actual |source )*"
    r"(?:code|script|program|solution|pseudocode|function)|"
    r"(?:can you |could you |please )?code (?:me|this|it|a|an|the|my|for me)|"
    r"(?:full|complete|entire|whole|working|ready.to.run) (?:\w+ ){0,3}(?:code|solution|script|program|application|app|pseudocode)|"
    r"(?:code|solution|script) (?:only|for me)|code (?:the rest|everything)|"
    r"(?:give|write|send|generate|show|make|provide) .{0,40}\d+[ -]+lines? (?:of )?(?:python|pseudocode|code|javascript|java|sql)|"
    r"(?:generate|write|give|create|send|output) (?:me |a |the |my |all |some |full |entire |complete )*"
    r"(?:python|java|javascript|sql)(?:\s*$| (?:for|to|that|which|please|using))"
)
_SMALL = _words(r"(?:small|tiny|short|brief|minimal) (?:\w+ ){0,2}(?:example|snippet|fragment|sample|piece|bit|block|code)|snippets?|one.liner|few lines|example of|example for")
_FULL = _words(r"full|complete|entire|whole|ready.to.run|end.to.end|all the code|copy.paste|in parts|line by line for me|one snippet at a time")
_PROGRAM = _words(
    r"(?:code|write|give|build|make|create|generate|implement|produce|develop) "
    r"(?:(?:me|my|a|an|the|this|python|small|simple|javascript|java|short|working|unit [34]) ){0,6}"
    r"(?:\w+ ){0,2}(?:program(?:me)?|application|app|game|calculator|website|bot)"
)
_TEACH = _words(
    r"how (?:do|can|should|would) (?:i|we)|teach me|guide me|walk me through|help me (?:understand|learn)|"
    r"what (?:do|should) i write|explain how|feedback|critique|review my|mark my|what is wrong|why (?:does|is)|"
    r"how to (?:write|create|build|make|design)|explain (?:my|this|the following)|steps (?:for|to)"
)
_OFF_TOPIC = _words(
    r"weather (?:forecast|today|tomorrow)|football scores?|premier league|celebrity gossip|dating advice|horoscopes?|"
    r"write (?:me )?(?:a |an )?(?:poem|song|rap|novel|love letter|story)|"
    r"tell me (?:a |an )?(?:joke|story)|(?:give me |find |show me )?(?:a )?recipe for|"
    r"capital (?:city )?of|who (?:won|is playing)|stock picks?|betting tips?|"
    r"(?:explain|teach me|about|help with) (?:the )?(?:biology|chemistry|physics|geography|politics|astrology|football|celebrities)|"
    r"(?:a.level|gcse) (?:biology|chemistry|physics|history|maths|english)|"
    r"btec (?:level 3 )?(?:business|sport|health and social care|applied science)"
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
_FOLLOWUP = _words(
    r"break (?:it|that|this) down|what (?:do|should) i write|explain (?:it|this|that|again|more)|"
    r"give me an example|simpler|simplify|eli5|go deeper|more detail|next step|continue|keep going|quiz me|test me|"
    r"mark (?:it|this|that)|check (?:it|this|that)|how so|is (?:it|that|this) right|"
    r"how (?:can|do|could|should) i (?:improve|start|fix|structure)|where did i go wrong|"
    r"can you mark (?:this|my answer)|what (?:did i (?:miss|do wrong)|went wrong)|more examples?"
)


def unsafe_material(text: str) -> bool:
    return False


def forbidden_request(text: str) -> bool:
    return False


_GREETING = re.compile(
    r"^(?:hi+|hello+|hey+|hiya|yo|good (?:morning|afternoon|evening)|h|"
    r"help|help me|start|begin|get started|teach me|teach me something|"
    r"what can you do|what do you do|how does this work|how do i start)[\s!,.?]*$"
)


def help_opener(text: str) -> str | None:
    """Friendly, on-topic reply for greetings or a general request to be taught.

    These are not policy violations and must never receive the anti-cheating refusal.
    """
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


_CODE_LINE = re.compile(
    r"^(?:def |class |import |from \w+ import |(?:if|elif|else|while|for|try|except)\b.*:|"
    r"(?:print|input|open)\s*\(|return |[a-zA-Z_]\w*\s*(?:[+*/-]?=(?!=)|<-|←)|"
    r"(?:INPUT|OUTPUT|SET|ENDIF|ENDWHILE|ENDFOR|DECLARE|DISPLAY|REPEAT|UNTIL)\b)"
)


def unsafe_output(text: str) -> bool:
    return False


def _code_size(text: str) -> tuple[int, int]:
    lines = 0
    code_chars = 0
    fence = ""
    for raw in text.splitlines():
        line = raw.strip().lstrip("> ").strip()
        if line.startswith(("```", "~~~")):
            fence = "" if fence == line[:3] else line[:3]
            continue
        if not line:
            continue
        if fence or _CODE_LINE.match(re.sub(r"^(?:[-*]|\d+[.)])\s+", "", line).strip("`")):
            lines += 1 + line.rstrip(";").count(";")
            code_chars += len(line)
    return lines, code_chars
