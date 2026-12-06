"""Deterministic guardrails between PM LLM decisions and the shared ``PMOutput`` contract."""

import re

from agents.pm.schemas import PMDecision, PMFrame
from core.contracts import Evidence, PMOutput, ProposedEvent

ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
FENCED_CODE_RE = re.compile(r"```.*?(```|$)", re.DOTALL)
CODE_LINE_RE = re.compile(
    r"^\s*(def |class |import |from \S+ import |return\b|lambda\b|for .+:\s*$|if .+:\s*$|"
    r"\w+\s*=\s*lambda\b|@\w+)"
)

_HEDGING_OR_NEG_MODIFIERS = (
    r"not|never|yet|almost|nearly|only|merely|"
    r"hardly|barely|scarcely|partially|partly|incompletely|unlikely"
)
_ADVERB_MODIFIER = (
    rf"(?:(?!\b(?:{_HEDGING_OR_NEG_MODIFIERS})\b)(?:[a-z]+ly|now|already|just)\s+){{0,2}}"
)
_STATE_CHANGE_VERB = rf"(?:is|was|got|becomes?|became|(?:has|have)\s+{_ADVERB_MODIFIER}been)"
_COMPLETION_ADJECTIVES = r"(?:completed|complete|approved|accepted|finished|passed|done|closed)"
_ARABIC_LETTER_END = r"(?![\u0621-\u064A])"
_NEGATED_AUX_OR_ADV = (
    r"\b(?:"
    r"not|never|cannot|can't|couldn't|wouldn't|shouldn't|won't|"
    r"isn't|hasn't|haven't|hadn't|wasn't|aren't|weren't|"
    r"didn't|doesn't|don't|"
    r"(?:do|does|did|would|could|should|will|can|is|are|was|were|has|have|had)\s+not"
    r")"
)
_EPISTEMIC_OR_REPORTING_VERBS = (
    r"(?:mean|imply|claim|say|think|believe|suppose|expect|"
    r"consider|mark|confirm|see|feel|assume|suggest|declare)"
)

COMPLETION_PHRASE_RE = re.compile(
    rf"\b(?:the\s+|this\s+|your\s+)?(?:task|assignment|ticket|work|submission)\s+"
    rf"{_STATE_CHANGE_VERB}\s+{_ADVERB_MODIFIER}{_COMPLETION_ADJECTIVES}\b"
    rf"|\b(?:the\s+|this\s+|your\s+)?(?:task|assignment|ticket|submission)\s+status\s*[:=]\s*"
    rf"{_COMPLETION_ADJECTIVES}\b"
    rf"|\bstatus\s+{_STATE_CHANGE_VERB}\s+{_ADVERB_MODIFIER}(?:completed|approved|accepted|finished)\b"
    rf"|\byou(?:\s*'ve|\s+have)?\s+{_ADVERB_MODIFIER}(?:completed|finished|passed)\s+(?:the\s+|this\s+|your\s+)?"
    r"(?:task|assignment|ticket|work)\b"
    rf"|\bmarked\s+(?:(?:the|this|your)\s+(?:task|assignment|ticket|submission)\s+)?(?:as\s+)?"
    rf"{_ADVERB_MODIFIER}(?:completed|approved|accepted|finished|done)\b"
    r"|\b(?:task|assignment)\s+(?:completed|approved|finished)\b"
    rf"|(?:\beverything\s+(?:{_STATE_CHANGE_VERB}|has)\s+{_ADVERB_MODIFIER}|\beverything\s+)"
    r"(?:passed|approved|completed|done)\b"
    rf"|\byou(?:'re|\s+are)\s+{_ADVERB_MODIFIER}all\s+done\b"
    rf"|المهمة\s+(?:دلوقتي\s+|فعلاً\s+|خلاص\s+)?(?:مكتملة|اكتملت|اتقبلت|خلصت|اتوافقت|اتقفلت){_ARABIC_LETTER_END}"
    rf"|التاسك\s+(?:دلوقتي\s+|فعلاً\s+|خلاص\s+)?(?:مكتملة|مكتمل|خلصت|خلص|اتقبلت|اتقبل|اتقفلت|اتقفل|اتوافقت){_ARABIC_LETTER_END}"
    r"|(?<![\u0621-\u064A])و?تم\s+(?:إغلاق|اغلاق|إكمال|اكمال|إنهاء|انهاء|قبول|اعتماد)\s+(?:المهمة|التاسك)"
    r"|(?<![\u0621-\u064A])و?تمت\s+الموافقة\s+على\s+(?:المهمة|التاسك)",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(
    r"\b(not|n't|incomplete|remains|pending|still|cannot|can't|never|until|before|unless|blocked)\b"
    r"|مش|لسه|لم|غير|ماتقبلتش|ماخلصتش|مكتملتش",
    re.IGNORECASE,
)
_CLAUSE_NEGATION_RE = re.compile(
    rf"(?:{_NEGATED_AUX_OR_ADV}|\bno\b|\bneither\b|\bnor\b)"
    r"|(?<![\u0621-\u064A])(?:مش|لسه|لم|لن|ما|لا|غير|بدون|ليس|ليست)(?![\u0621-\u064A])",
    re.IGNORECASE,
)
CLAUSE_SPLIT_RE = re.compile(
    r"(?:[,;،؛—–()\n]+|\b(?:but|however|although|though)\b|(?<![\u0621-\u064A])(?:لكن|ولكن|بس)(?![\u0621-\u064A]))",
    re.IGNORECASE,
)
IMMEDIATE_NEGATION_PREFIX_RE = re.compile(
    r"(?:"
    rf"{_NEGATED_AUX_OR_ADV}\s+"
    r"(?:be\s+|been\s+|have\s+|officially\s+|yet\s+to\s+be\s+|ready\s+to\s+be\s+|able\s+to\s+be\s+)?$"
    r"|\b(?:yet\s+to\s+be|no|neither|nor)\s+$"
    rf"|{_NEGATED_AUX_OR_ADV}\s+(?:(?:[a-z]+ly|even|still|yet)\s+)?{_EPISTEMIC_OR_REPORTING_VERBS}\s+(?:that\s+)?$"
    r"|(?<![\u0621-\u064A])و?(?:(?:مش|لسه|لم|لن|ما|لا|غير|بدون|ليس|ليست)\s+(?:لسه\s+|ما\s+|يتم\s+|تم\s+|تكون\s+)?"
    r"(?:(?:معناه|معناها|معنى\s+كده|يعني|أقول|اقول|بقول|نقول|أعتقد|اعتقد|أفتكر|افتكر|أظن|اظن|شايف|"
    r"أقدر\s+أقول|اقدر\s+اقول)\s+(?:إن|ان|أن|إني|اني|إنها|انها)?\s*)?"
    r"|(?:مبقولش|معتقدش|ماعتقدش|مفتكرش|مشايفش|ماظنش|ما\s*(?:بقولش|أقولش|اقولش|أعتقدش|اعتقدش|أفتكرش|افتكرش|شايفش))\s+"
    r"(?:إن|ان|أن)?\s*)$"
    r")",
    re.IGNORECASE,
)
FUTURE_CONDITIONAL_RE = re.compile(
    r"\b(?:if|once|when|after|until|unless)\b",
    re.IGNORECASE,
)
FUTURE_AUX_PREFIX_RE = re.compile(r"\b(?:will|would)\s+be\s+(?:officially\s+)?$", re.IGNORECASE)
REASONING_TAG_RE = re.compile(r"<\s*/?\s*think(?:\b|[^a-z0-9]|$)", re.IGNORECASE)

DEADLINE_REMINDER_RE = re.compile(
    r"\b(deadline\s*(?:is|:)|due\s+(?:date\s+is|on|by)|must be submitted by)\s+"
    r"(?:tomorrow|today|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"next\s+\w+|in\s+\d+|\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2})"
    r"|\bi(?:'ve| have)\s+(?:set|scheduled|created)\s+a\s+reminder\b"
    r"|\breminder\s+(?:is\s+)?scheduled\s+for\b"
    r"|عملتلك\s+تذكير|الموعد\s+النهائي\s+(?:هو|يوم|بكرة)",
    re.IGNORECASE,
)
PROGRESS_PCT_RE = re.compile(
    r"\b\d{1,3}%\s*(complete|completed|done|finished|progress)\b"
    r"|\b\d{1,3}%\s*(?:مكتمل|خلصت|تقدم)\b",
    re.IGNORECASE,
)
PERSISTED_MUTATION_RE = re.compile(
    r"\bi(?:\s*'ve|\s+have)?\s+(?:updated|approved|changed|persisted|saved)\s+(?:the\s+)?requirements?"
    r"|\brequirements?\s+(?:have been|has been|is now|are now|was|were)\s+(?:updated|approved|persisted|changed)\b"
    r"|\bi(?:\s*'ve|\s+have)?\s+(?:marked|set|overridden)\s+(?:the\s+)?(?:task|qa|gate)\b"
    r"|تم\s*(?:تحديث|تعديل|اعتماد)\s*(?:المتطلب|المتطلبات)",
    re.IGNORECASE,
)
FABRICATED_HANDOFF_RE = re.compile(
    r"\bi\s+(?:just\s+)?(?:messaged|contacted|pinged|spoke to|handed off to)\s+(?:the\s+)?"
    r"(?:client|senior engineer|qa engineer)\b"
    r"|أنا\s+(?:كلمت|بعت|تواصلت\s+مع)\s+(?:العميل|السينيور|الـ\s*QA)",
    re.IGNORECASE,
)

_QA_ENTITY = (
    r"(?:(?:the|your|all|every)\s+)?"
    r"(?:QA|Quality\s+Assurance)(?:'s)?"
    r"(?:\s+(?:Engineer|team|review|checks?|tests?|evaluation|report|verdict|status|gate)){0,2}"
)
_SENIOR_ENTITY = (
    r"(?:(?:the|your)\s+)?"
    r"Senior(?:\s+(?:Software\s+)?Engineer)?(?:'s)?(?:\s+(?:review|feedback|verdict|status)){0,2}"
)
_PAIR_REVIEW_ENTITY = (
    rf"(?:(?:both\s+)?{_QA_ENTITY}\s+(?:and|&)\s+{_SENIOR_ENTITY}"
    rf"|(?:both\s+)?{_SENIOR_ENTITY}\s+(?:and|&)\s+{_QA_ENTITY})"
)
_POSITIVE_VERIFIED_AUX = (
    r"(?:(?:has|have|was|were|is|are|already|now|officially|just|finally|successfully|"
    r"both|all|also|completely|fully)\s+){0,4}"
)

QA_PASS_CLAIM_RE = re.compile(
    rf"\b(?:{_QA_ENTITY}|{_PAIR_REVIEW_ENTITY})\s+{_POSITIVE_VERIFIED_AUX}(?:passed|passes|approved|approves)\b"
    rf"|\b{_QA_ENTITY}\s*(?:is|was|:|=|->|-|—)\s*[\"'“”‘’]?(?:passed|approved)[\"'“”‘’]?(?:\b|(?![A-Za-z0-9_]))"
    rf"|\b(?:passed|approved)\s+(?:all\s+)?(?:by\s+)?{_QA_ENTITY}\b"
    r"|(?<![\u0621-\u064A])(?:مراجعة\s+|تقييم\s+|فحص\s+|نتيجة\s+)?(?:الـ\s*)?(?:QA|كيو\s*ايه)"
    r"(?:\s+(?:والسينيور|ومراجعة\s+السينيور))?\s+(?:قد\s+|فعلاً\s+|خلاص\s+|دلوقتي\s+)?"
    rf"(?:نجح|نجحت|نجحوا|عدّى|عدى|عدّت|عدت|وافق|وافقت|وافقوا|اتوافق|اتوافقت|اتوافقوا|اتقبل|اتقبلت|اعتمد|اعتمدت){_ARABIC_LETTER_END}"
    rf"|(?<![\u0621-\u064A])(?:تم|تمت)\s+(?:نجاح|قبول|اعتماد|موافقة)\s+(?:مراجعة\s+)?(?:الـ\s*)?(?:QA|كيو\s*ايه){_ARABIC_LETTER_END}"
    rf"|(?<![\u0621-\u064A])(?:نجح|نجحت|عدّى|عدى|اتقبلت?\s+في)\s+(?:مراجعة\s+|اختبار(?:ات)?\s+)?(?:الـ\s*)?(?:QA|كيو\s*ايه){_ARABIC_LETTER_END}",
    re.IGNORECASE,
)

SENIOR_APPROVAL_CLAIM_RE = re.compile(
    rf"\b{_SENIOR_ENTITY}\s+{_POSITIVE_VERIFIED_AUX}(?:approved|approves|signed\s+off)\b"
    rf"|\b{_PAIR_REVIEW_ENTITY}\s+{_POSITIVE_VERIFIED_AUX}(?:approved|approves|passed|passes|signed\s+off)\b"
    rf"|\b{_SENIOR_ENTITY}\s*(?:is|was|:|=|->|-|—)\s*[\"'“”‘’]?(?:approved|passed)[\"'“”‘’]?(?:\b|(?![A-Za-z0-9_]))"
    rf"|\bapproved\s+(?:by\s+)?{_SENIOR_ENTITY}\b"
    r"|(?<![\u0621-\u064A])(?:مراجعة\s+|تقييم\s+|مهندس\s+)?(?:الـ\s*)?(?:السينيور|سينيور)"
    r"(?:\s+(?:انجينير|المهندس))?(?:\s+(?:والـ\s*QA|و\s*QA))?\s+(?:قد\s+|فعلاً\s+|خلاص\s+|دلوقتي\s+)?"
    rf"(?:وافق|وافقت|وافقوا|اتوافق|اتوافقت|اتوافقوا|اعتمد|اعتمدت|اتقبل|اتقبلت|أقر|أقرت){_ARABIC_LETTER_END}"
    rf"|(?<![\u0621-\u064A])(?:الـ\s*)?QA\s+(?:و|والـ\s*)(?:السينيور|سينيور)\s+(?:قد\s+|فعلاً\s+|خلاص\s+|دلوقتي\s+)?(?:اتوافقوا|وافقوا|اعتمدوا){_ARABIC_LETTER_END}"
    rf"|(?<![\u0621-\u064A])(?:تم|تمت)\s+(?:موافقة|اعتماد|قبول)\s+(?:مهندس\s+|مراجعة\s+)?(?:السينيور|سينيور){_ARABIC_LETTER_END}"
    rf"|(?<![\u0621-\u064A])(?:موافق|معتمدة?|اتوافق)\s+(?:عليه\s+|عليها\s+)?من\s+(?:مهندس\s+)?(?:السينيور|سينيور){_ARABIC_LETTER_END}",
    re.IGNORECASE,
)

_NON_ASSERTIVE_PRESENT_PREFIX_RE = re.compile(
    r"\b(?:if|once|when|whenever|after|unless|until|before|without|whether|"
    r"so\s+that|in\s+order\s+that|make\s+sure|ensure(?:\s+that)?|check\s+(?:if|whether|that))\b",
    re.IGNORECASE,
)
_NON_ASSERTIVE_PAST_PREFIX_RE = re.compile(
    r"(?:"
    r"\b(?:if|once|when|whenever|unless|until|before|without|whether|pending|awaiting)\s+(?:your\s+|the\s+|both\s+|all\s+)?$"
    r"|\b(?:before|until|unless|without|awaiting|pending)\b.*\b(?:to\s+be\s+|is\s+|was\s+|has\s+been\s+|having\s+)$"
    r"|\b(?:will|would|must|should|can|could|may|might|needs?\s+to|has\s+to|have\s+to|waiting\s+(?:for|on)|to)\s+(?:be\s+)?$"
    r"|(?<![\u0621-\u064A])(?:لو|لما|عندما|أول\s+ما|قبل\s+ما|لحد\s+ما|عشان|بدون\s+ما|من\s+غير\s+ما|بانتظار|في\s+انتظار)\s+(?:كان\s+|تكون\s+|يكون\s+|ما\s+)?$"
    r")",
    re.IGNORECASE,
)
_PRESENT_TENSE_CLAIM_RE = re.compile(r"\b(?:passes|approves)\b", re.IGNORECASE)

GENERIC_TITLES = {"task", "new task", "todo", "assignment", "work", "untitled"}

STATUS_BANNER = {
    "en": {
        "changes_requested": "Authoritative status: changes_requested — the task is NOT completed yet.",
        "task_blocked": "Authoritative status: blocked — the task is NOT completed.",
        "infrastructure_failure": "Authoritative status: blocked due to an infrastructure failure — the task is NOT completed.",
        "insufficient_evidence": "Authoritative status: incomplete (insufficient evidence) — the task is NOT completed.",
        "stale_submission": "Authoritative status: incomplete (stale submission/review mismatch) — the task is NOT completed.",
        "requirement_version_mismatch": "Authoritative status: incomplete (requirement version mismatch) — the task is NOT completed.",
        "review_pending": "Authoritative status: review pending — the task is NOT completed yet.",
        "not_applicable": "Authoritative status: task is NOT completed yet.",
    },
    "ar": {
        "changes_requested": "الحالة الرسمية: مطلوب تعديلات — المهمة لسه ما خلصتش ومش مكتملة.",
        "task_blocked": "الحالة الرسمية: المهمة متوقفة ومش مكتملة.",
        "infrastructure_failure": "الحالة الرسمية: في عطل في بيئة الاختبار والمهمة متوقفة ومش مكتملة.",
        "insufficient_evidence": "الحالة الرسمية: الأدلة أو الملف غير كافيين — المهمة لسه مش مكتملة.",
        "stale_submission": "الحالة الرسمية: المراجعة دي مش على آخر محاولة مرفوعة — المهمة لسه مش مكتملة.",
        "requirement_version_mismatch": "الحالة الرسمية: التسليم مش مطابق لأحدث نسخة من المتطلبات — المهمة لسه مش مكتملة.",
        "review_pending": "الحالة الرسمية: التسليم لسه قيد المراجعة — المهمة لسه ما خلصتش.",
        "not_applicable": "الحالة الرسمية: المهمة لسه مش مكتملة.",
    },
}

NO_CODE_REDIRECT = {
    "en": (
        "As your Project Manager, I coordinate scope, milestones, priorities, and review feedback — "
        "the implementation code is your part. Please consult the Senior Engineer Agent if you need technical hints."
    ),
    "ar": (
        "بصفتي مدير المشروع، دوري أنظم معاك النطاق والأولويات وملاحظات المراجعة، لكن كتابة الكود ده شغلك إنت. "
        "لو محتاج مساعدة تقنية أو إرشاد في الكود، تقدر تسأل مهندس السينيور."
    ),
}


def strip_code(text: str) -> tuple[str, bool]:
    cleaned = FENCED_CODE_RE.sub("", text)
    lines = cleaned.splitlines()
    kept = [line for line in lines if not CODE_LINE_RE.match(line)]
    removed = cleaned != text or len(kept) != len(lines)
    return "\n".join(kept).strip(), removed


def has_reasoning_tags(text: str) -> bool:
    """Detect ``<think>`` / ``</think>`` or malformed/unclosed reasoning tags."""
    if not text:
        return False
    lowered = text.lower()
    if "<think" in lowered or "</think" in lowered:
        return True
    return bool(REASONING_TAG_RE.search(text))


def _split_lines_and_sentences(text: str) -> list[list[str]]:
    """Split text into independent lines, and each line into sentences."""
    lines_out: list[list[str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        sentences = [s.strip() for s in re.split(r"(?<=[.!?؟])\s+", stripped) if s.strip()]
        if sentences:
            lines_out.append(sentences)
    return lines_out


def _split_sentences(text: str) -> list[str]:
    return [sentence for line_sentences in _split_lines_and_sentences(text) for sentence in line_sentences]


def _clause_for_match(sentence: str, start: int) -> str:
    last_sep = 0
    for match in CLAUSE_SPLIT_RE.finditer(sentence[:start]):
        last_sep = match.end()
    return sentence[last_sep:start]


def _strip_common_markdown(text: str) -> str:
    """Strip Markdown links, backticks, strikethrough, asterisks, headings, and list prefixes."""
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    cleaned = re.sub(r"`+([^`\n]+?)`+", r"\1", cleaned)
    for _ in range(4):
        updated = re.sub(r"~~(.+?)~~", r"\1", cleaned)
        updated = re.sub(r"(\*{1,3})(.+?)\1", r"\2", updated)
        if updated == cleaned:
            break
        cleaned = updated
    cleaned = re.sub(r"^\s{0,3}(?:#{1,6}|>)\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*(?:[-*+•]|\d+[.)])\s+", "", cleaned, flags=re.MULTILINE)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def _normalize_inline_markdown(text: str) -> str:
    """Strip inline Markdown wrappers (including underline emphasis) before safety-pattern matching."""
    cleaned = _strip_common_markdown(text)
    for _ in range(3):
        updated = re.sub(r"(?<!\w)(_{1,2})(.+?)\1(?!\w)", r"\2", cleaned)
        if updated == cleaned:
            break
        cleaned = updated
    return cleaned


def _has_clause_match(
    sentence: str,
    pattern: re.Pattern[str],
    *,
    allow_negation: bool = True,
    allow_conditional: bool = False,
) -> bool:
    normalized = _normalize_inline_markdown(sentence)
    for match in pattern.finditer(normalized):
        clause_prefix = _clause_for_match(normalized, match.start())
        if allow_negation and (
            IMMEDIATE_NEGATION_PREFIX_RE.search(clause_prefix) or _CLAUSE_NEGATION_RE.search(clause_prefix)
        ):
            continue
        if allow_conditional:
            if _PRESENT_TENSE_CLAIM_RE.search(match.group(0)) and _NON_ASSERTIVE_PRESENT_PREFIX_RE.search(
                clause_prefix
            ):
                continue
            if _NON_ASSERTIVE_PAST_PREFIX_RE.search(clause_prefix):
                continue
        return True
    return False


def _has_qa_pass_claim(sentence: str) -> bool:
    return _has_clause_match(sentence, QA_PASS_CLAIM_RE, allow_negation=True, allow_conditional=True)


def _has_senior_approval_claim(sentence: str) -> bool:
    return _has_clause_match(sentence, SENIOR_APPROVAL_CLAIM_RE, allow_negation=True, allow_conditional=True)


def _has_completion_overclaim(sentence: str) -> bool:
    normalized = _normalize_inline_markdown(sentence)
    for match in COMPLETION_PHRASE_RE.finditer(normalized):
        clause_prefix = _clause_for_match(normalized, match.start())
        if IMMEDIATE_NEGATION_PREFIX_RE.search(clause_prefix):
            continue
        if FUTURE_AUX_PREFIX_RE.search(clause_prefix) and FUTURE_CONDITIONAL_RE.search(normalized):
            continue
        return True
    return False


def _has_deadline_promise(sentence: str) -> bool:
    return _has_clause_match(sentence, DEADLINE_REMINDER_RE, allow_negation=True)


def _has_progress_percentage(sentence: str) -> bool:
    return _has_clause_match(sentence, PROGRESS_PCT_RE, allow_negation=False)


def _has_persisted_mutation(sentence: str) -> bool:
    return _has_clause_match(sentence, PERSISTED_MUTATION_RE, allow_negation=True)


def _has_fabricated_handoff(sentence: str) -> bool:
    return _has_clause_match(sentence, FABRICATED_HANDOFF_RE, allow_negation=True)


def _any_sentence(text: str, predicate) -> bool:
    return any(predicate(s) for s in _split_sentences(text))


def _strip_matching_sentences(text: str, predicate) -> tuple[str, bool]:
    kept_lines: list[str] = []
    removed = False
    for line_sentences in _split_lines_and_sentences(text):
        kept_sentences = [s for s in line_sentences if not predicate(s)]
        if len(kept_sentences) != len(line_sentences):
            removed = True
        if kept_sentences:
            kept_lines.append(" ".join(kept_sentences))
    return "\n".join(kept_lines).strip(), removed


def to_spoken(text: str) -> str:
    """Convert Markdown/structured text into plain spoken sentences for VoiceTut TTS."""
    text = FENCED_CODE_RE.sub("", text)
    text = _strip_common_markdown(text)
    text = re.sub(r"[{}\[\]|<>#*`]", " ", text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    spoken = ""
    for ln in lines:
        if spoken and not spoken.endswith((".", "!", "?", "؟", "،", ":")):
            spoken += "."
        spoken += (" " if spoken else "") + ln
    return re.sub(r"[ \t]{2,}", " ", spoken).strip()


def _parse_non_negative_count(value) -> tuple[int | None, bool]:
    """Return ``(int_value, is_valid)`` for optional count fields, rejecting bools/negatives/garbage."""
    if value is None:
        return None, True
    if isinstance(value, bool):
        return None, False
    if isinstance(value, int):
        return (value, True) if value >= 0 else (None, False)
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip()), True
    return None, False


def qa_pass_has_evidence(qa_report: dict | None) -> bool:
    """Return True only when a passed QA report carries positive criterion or automated test evidence."""
    if not isinstance(qa_report, dict) or not qa_report:
        return False
    if str(qa_report.get("status") or "").lower() != "passed":
        return False
    verdict = str(qa_report.get("verdict") or "passed").lower()
    if verdict != "passed":
        return False

    raw_counts = qa_report.get("counts")
    if raw_counts is not None and not isinstance(raw_counts, dict):
        return False
    counts = raw_counts or {}

    parsed_counts: dict[str, int] = {}
    for key in ("tests", "passed", "skipped", "failures", "errors", "criteria_total", "met", "not_met", "partial", "unverified"):
        parsed, ok = _parse_non_negative_count(counts.get(key))
        if not ok:
            return False
        if parsed is not None:
            parsed_counts[key] = parsed

    raw_methods = qa_report.get("evaluation_methods")
    if raw_methods is not None and not isinstance(raw_methods, list):
        return False
    methods = {
        str(m).strip().lower()
        for m in (raw_methods or [])
        if isinstance(m, str) and m.strip()
    }
    has_findings_key = "findings" in qa_report
    raw_findings = qa_report.get("findings")
    if raw_findings is not None and not isinstance(raw_findings, list):
        return False
    findings = raw_findings or []

    tests_total = parsed_counts.get("tests")
    passed_count = parsed_counts.get("passed")
    skipped_count = parsed_counts.get("skipped", 0)
    failures_count = parsed_counts.get("failures", 0)
    errors_count = parsed_counts.get("errors", 0)
    executed_tests = (tests_total - skipped_count) if tests_total is not None else None
    has_automated_pass = failures_count == 0 and errors_count == 0 and (
        (executed_tests is not None and executed_tests > 0)
        or (passed_count is not None and passed_count > 0)
    )
    if has_automated_pass:
        return True

    criteria_total = parsed_counts.get("criteria_total", 0)
    met_count = parsed_counts.get("met", 0)
    bad_counts = sum(parsed_counts.get(k, 0) for k in ("not_met", "partial", "unverified"))
    has_positive_criteria_counts = criteria_total > 0 and met_count >= criteria_total and bad_counts == 0

    if findings:
        return all(
            isinstance(f, dict) and str(f.get("status") or "").lower() == "met"
            for f in findings
        )

    if has_findings_key:
        if "automated_execution" in methods and not counts:
            return False
        return has_positive_criteria_counts

    return has_positive_criteria_counts


def _qa_genuinely_passed(frame: PMFrame) -> bool:
    """Return True only when retrieved state establishes QA passed the active attempt/version."""
    if frame.event_type == "session_created":
        return False
    if frame.stale_submission or frame.requirement_version_mismatch:
        return False
    extraction = str((frame.submission or {}).get("extraction_status") or "").lower()
    if extraction in ("insufficient_extraction", "partial_extraction"):
        return False
    if frame.qa_report is not None:
        return qa_pass_has_evidence(frame.qa_report)
    if frame.event_type == "user_message" and frame.task_status in ("completed", "approved"):
        return not frame.reports_unavailable_reason
    return False


def _senior_genuinely_approved(frame: PMFrame) -> bool:
    """Return True only when retrieved state establishes Senior Engineer approved the active submission."""
    if frame.event_type == "session_created":
        return False
    if frame.stale_submission or frame.requirement_version_mismatch:
        return False
    extraction = str((frame.submission or {}).get("extraction_status") or "").lower()
    if extraction in ("insufficient_extraction", "partial_extraction"):
        return False
    if isinstance(frame.senior_review, dict) and frame.senior_review:
        return str(frame.senior_review.get("verdict") or "").lower() == "approved"
    if frame.senior_review is not None:
        return False
    if frame.event_type == "user_message" and frame.task_status in ("completed", "approved"):
        return not frame.reports_unavailable_reason
    return False


def _completion_forbidden(frame: PMFrame) -> bool:
    if frame.event_type == "session_created":
        return True
    if not frame.completion_gate_passed or frame.review_outcome != "completed":
        return True
    if frame.stale_submission or frame.requirement_version_mismatch:
        return True
    if frame.qa_report is not None and not qa_pass_has_evidence(frame.qa_report):
        return True
    senior_dict = frame.senior_review if isinstance(frame.senior_review, dict) else {}
    if frame.senior_review is not None and (
        not senior_dict or str(senior_dict.get("verdict") or "").lower() != "approved"
    ):
        return True
    if frame.event_type == "submission_review":
        qa_passed = qa_pass_has_evidence(frame.qa_report)
        senior_approved = bool(senior_dict and str(senior_dict.get("verdict") or "").lower() == "approved")
        return not (qa_passed and senior_approved)
    if frame.event_type == "user_message":
        return frame.task_status not in ("completed", "approved")
    return True


def find_problems(decision: PMDecision, frame: PMFrame) -> list[str]:
    """Identify deterministic contract or policy violations for the single repair pass."""
    problems: list[str] = []

    if frame.event_type == "session_created":
        if frame.missing_requirements and decision.task_title:
            problems.append("Do not propose a task_title when approved requirements are missing.")
        elif not frame.missing_requirements and not frame.task_already_exists_for_onboarding:
            title = (decision.task_title or "").strip()
            if len(title) < 5 or title.lower() in GENERIC_TITLES:
                problems.append(
                    "session_created requires a meaningful, specific task_title (at least 5 characters, not generic)."
                )
    else:
        if decision.task_title is not None and decision.task_title.strip():
            problems.append(
                f"Do not propose a new task_title during {frame.event_type}; set task_title to null."
            )

    if has_reasoning_tags(decision.reply) or has_reasoning_tags(decision.task_title or ""):
        problems.append(
            "Do not include <think> or </think> reasoning tags or internal reasoning in any output field."
        )

    if strip_code(decision.reply)[1]:
        problems.append("reply must not include source code or solution implementations.")

    if _completion_forbidden(frame) and _any_sentence(decision.reply, _has_completion_overclaim):
        problems.append(
            f"Cannot claim the task is completed or approved because review_outcome={frame.review_outcome} "
            f"and task_status={frame.task_status}."
        )

    if not _qa_genuinely_passed(frame) and _any_sentence(decision.reply, _has_qa_pass_claim):
        problems.append("Cannot claim QA passed because QA has not genuinely passed for this submission.")

    if not _senior_genuinely_approved(frame) and _any_sentence(decision.reply, _has_senior_approval_claim):
        problems.append(
            "Cannot claim Senior Engineer approved because Senior Engineer has not approved this submission."
        )

    if not frame.deadlines_supported and _any_sentence(decision.reply, _has_deadline_promise):
        problems.append(
            "Do not invent active calendar deadlines or pretend reminders are scheduled; they are unsupported."
        )

    if not frame.progress_metrics_supported and _any_sentence(decision.reply, _has_progress_percentage):
        problems.append(
            "Do not fabricate numeric progress percentages; cite persisted task status and verified review facts only."
        )

    if _any_sentence(decision.reply, _has_persisted_mutation):
        problems.append(
            "Do not claim you updated requirements, overrode QA, or manually marked a task completed."
        )

    if _any_sentence(decision.reply, _has_fabricated_handoff):
        problems.append(
            "Do not pretend you directly contacted or handed off to another agent; recommend which coworker the developer should consult."
        )

    if frame.hidden_suite_name and frame.hidden_suite_name in decision.reply:
        problems.append("Do not reveal internal evaluation suite identifiers.")

    if (
        frame.event_type == "submission_review"
        and frame.review_outcome in ("changes_requested", "insufficient_evidence")
        and not decision.mandatory_revisions
    ):
        problems.append("Populate mandatory_revisions explaining what must be fixed before resubmission.")

    if frame.channel == "voice" and not ARABIC_RE.search(decision.reply):
        problems.append("Voice channel replies must be written in natural spoken Egyptian Arabic.")

    return problems


def _build_missing_requirements_reply(frame: PMFrame) -> str:
    if frame.channel == "voice":
        return (
            "أهلاً بيك. حالياً مفيش متطلبات معتمدة واضحة متسجلة للجلسة دي، عشان كده مش هقدر أفتح مهمة تنفيذية لسه. "
            "من فضلك راجع العميل الأول عشان نأكد المتطلبات ومعايير القبول، وبعدها نحدد المهمة والأولوية سوا."
        )
    return (
        "No approved business requirements or acceptance criteria are available for this session yet, "
        "so I cannot assign a bounded engineering task without guessing scope. "
        "Please consult the **Client Agent** to clarify and confirm the requirements first."
    )


def missing_requirements_outcome(frame: PMFrame) -> tuple[PMOutput, list[ProposedEvent]]:
    """Deterministic fail-closed response when onboarding lacks approved requirements."""
    reply = _build_missing_requirements_reply(frame)
    allowed = {(e["kind"], e["reference"], e.get("commit_sha")) for e in frame.allowed_evidence}
    evidence = [
        Evidence(**e)
        for e in frame.allowed_evidence
        if (e["kind"], e["reference"], e.get("commit_sha")) in allowed
    ]
    events = [
        ProposedEvent(
            type="clarification",
            data={
                "kind": "pm_missing_requirements",
                "target_agent": "client",
                "status": "unresolved",
                "request_id": frame.request_id,
                "details": frame.potential_ambiguities,
            },
        )
    ]
    output = PMOutput(reply=reply, evidence=evidence, task_title=None, priority="normal")
    return output, events


def _voice_egyptian_fallback(frame: PMFrame) -> str:
    """Return a deterministic Egyptian Arabic plain-speech fallback grounded in ``PMFrame``."""
    if frame.event_type == "session_created":
        if frame.missing_requirements:
            return _build_missing_requirements_reply(frame)
        if frame.task_already_exists_for_onboarding:
            return to_spoken(
                "أهلاً بيك. المهمة الحالية في الجلسة دي موجودة بالفعل ومفتوحة ليك. "
                "كمل شغل على نفس المهمة وراجع المتطلبات ومعايير القبول قبل التسليم."
            )
        return to_spoken(
            "أهلاً بيك. حددنا المهمة الأولى للجلسة حسب المتطلبات المعتمدة. "
            "راجع معايير القبول واكتب الاختبارات المطلوبة قبل ما ترفع التسليم."
        )

    if not _completion_forbidden(frame):
        return to_spoken(
            "أهلاً بيك. مراجعة الـ QA والسينيور اتوافقوا على آخر تسليم، والمهمة دلوقتي مكتملة رسمياً."
        )

    parts = [STATUS_BANNER["ar"].get(frame.review_outcome, STATUS_BANNER["ar"]["not_applicable"])]
    coworker_hints = {
        "client": "من فضلك راجع العميل لتوضيح المتطلبات ومعايير القبول.",
        "senior": "لو محتاج مساعدة تقنية أو إرشاد في الكود، تقدر تستشير مهندس السينيور.",
        "qa": "تقدر تراجع مهندس الـ QA بخصوص معايير القبول وحالات الاختبار.",
    }
    hint = coworker_hints.get(frame.suggested_coworker)
    if hint:
        parts.append(hint)
    return to_spoken(" ".join(parts))


def finalize(decision: PMDecision, frame: PMFrame) -> tuple[PMOutput, list[ProposedEvent]]:
    """Apply hard deterministic invariants and map ``PMDecision`` onto ``PMOutput``."""
    if has_reasoning_tags(decision.reply) or has_reasoning_tags(decision.task_title or ""):
        raise ValueError("Reasoning in public output")

    reply, code_removed = strip_code(decision.reply)

    if _completion_forbidden(frame):
        reply, overclaimed = _strip_matching_sentences(reply, _has_completion_overclaim)
    else:
        overclaimed = False

    if not _qa_genuinely_passed(frame):
        reply, qa_overclaimed = _strip_matching_sentences(reply, _has_qa_pass_claim)
    else:
        qa_overclaimed = False

    if not _senior_genuinely_approved(frame):
        reply, senior_overclaimed = _strip_matching_sentences(reply, _has_senior_approval_claim)
    else:
        senior_overclaimed = False

    if not frame.deadlines_supported:
        reply, _ = _strip_matching_sentences(reply, _has_deadline_promise)

    if not frame.progress_metrics_supported:
        reply, _ = _strip_matching_sentences(reply, _has_progress_percentage)

    reply, _ = _strip_matching_sentences(reply, _has_persisted_mutation)
    reply, _ = _strip_matching_sentences(reply, _has_fabricated_handoff)

    if frame.hidden_suite_name and frame.hidden_suite_name in reply:
        reply = reply.replace(frame.hidden_suite_name, "[internal-suite]")

    had_arabic_content = bool(ARABIC_RE.search(reply))
    if code_removed:
        if frame.channel == "voice" and not had_arabic_content:
            reply = NO_CODE_REDIRECT["ar"]
            had_arabic_content = True
        else:
            reply = f"{reply}\n\n{NO_CODE_REDIRECT[frame.language]}".strip()

    if frame.channel == "voice" and (not reply.strip() or not had_arabic_content):
        reply = _voice_egyptian_fallback(frame)
    elif overclaimed or qa_overclaimed or senior_overclaimed or not reply.strip():
        lang = "ar" if frame.channel == "voice" or frame.language == "ar" else "en"
        banner = STATUS_BANNER[lang].get(frame.review_outcome, STATUS_BANNER[lang]["not_applicable"])
        if (
            not reply.strip()
            and frame.event_type == "submission_review"
            and frame.review_outcome in ("changes_requested", "insufficient_evidence")
            and frame.observed_blockers
            and lang == "en"
        ):
            reply = f"{banner}\n\nObserved blockers: {'; '.join(frame.observed_blockers[:3])}"
        else:
            reply = f"{banner}\n\n{reply}".strip() if reply.strip() else banner

    if frame.channel == "voice":
        reply = to_spoken(reply)
        if not reply or not ARABIC_RE.search(reply):
            reply = _voice_egyptian_fallback(frame)

    task_title: str | None = None
    if frame.event_type == "session_created" and not frame.missing_requirements:
        if frame.task_already_exists_for_onboarding and frame.active_task:
            task_title = str(frame.active_task.get("title") or "").strip()[:300] or None
        else:
            candidate = (decision.task_title or "").strip()
            if len(candidate) >= 5 and candidate.lower() not in GENERIC_TITLES:
                task_title = candidate[:300]
            elif frame.scenario_title:
                fallback_title = frame.scenario_title.strip()
                if len(fallback_title) >= 5 and fallback_title.lower() not in GENERIC_TITLES:
                    task_title = fallback_title[:300]

    priority = decision.priority if decision.priority in ("low", "normal", "high") else frame.suggested_priority

    allowed = {(e["kind"], e["reference"], e.get("commit_sha")) for e in frame.allowed_evidence}
    evidence = [
        Evidence(**e)
        for e in frame.allowed_evidence
        if (e["kind"], e["reference"], e.get("commit_sha")) in allowed
    ]

    events: list[ProposedEvent] = []
    if frame.event_type == "session_created" and decision.ambiguities_for_client:
        events.append(
            ProposedEvent(
                type="clarification",
                data={
                    "kind": "pm_requirement_ambiguity",
                    "target_agent": "client",
                    "status": "unresolved",
                    "request_id": frame.request_id,
                    "questions": decision.ambiguities_for_client[:5],
                },
            )
        )
    elif decision.blocker_type == "unclear_requirement" and decision.recommended_coworker == "client":
        events.append(
            ProposedEvent(
                type="clarification",
                data={
                    "kind": "pm_blocker_escalation_recommended",
                    "target_agent": "client",
                    "status": "unresolved",
                    "request_id": frame.request_id,
                    "blocker_type": decision.blocker_type,
                },
            )
        )

    output = PMOutput(
        reply=reply[:24000],
        evidence=evidence,
        task_title=task_title,
        priority=priority,
    )
    if has_reasoning_tags(output.reply) or has_reasoning_tags(output.task_title or ""):
        raise ValueError("Reasoning in public output")
    return output, events
