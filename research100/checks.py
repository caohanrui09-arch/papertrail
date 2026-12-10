"""Deterministic checks the verifier applies before trusting the model's judgement."""
import re

CJK = re.compile(r'[\u4e00-\u9fff]')
WORD = re.compile(r'[a-z0-9]+')
INDEX_ONLY = re.compile(r'[\(\[]?\d+[\)\]]?[.。]?')


def _normal(text: str) -> str:
    return re.sub(r'\s+', '', (text or '').lower())


def _ascii_ratio(text: str) -> float:
    letters = sum(1 for c in text if c.isascii() and c.isalpha())
    total = sum(1 for c in text if c.isalpha())
    return letters / total if total else 0.0


def _words(text: str) -> set[str]:
    return set(WORD.findall(text.lower()))


def _bigrams(text: str) -> set[str]:
    chars = CJK.findall(text)
    return {''.join(chars[i:i + 2]) for i in range(len(chars) - 1)}


def check_answer(question: str, answer: str, quote: str) -> list[str]:
    """Return failure codes; empty list means the answer passes the hard rules."""
    text = (answer or '').strip()
    failures: list[str] = []
    if len(text) < 8:
        failures.append('too_short')
    if not any(c.isalnum() for c in text):
        failures.append('degenerate_punctuation')
    if INDEX_ONLY.fullmatch(text):
        failures.append('degenerate_index')
    if _normal(text) and _normal(text) == _normal(question):
        failures.append('restates_question')
    else:
        # Lexical overlap is only decidable when both sides use the same script.
        if _ascii_ratio(text) > 0.6 and _ascii_ratio(quote) > 0.6:
            if len(_words(text) & _words(quote)) < 2:
                failures.append('no_overlap')
        elif _ascii_ratio(text) < 0.2 and _ascii_ratio(quote) < 0.2:
            if len(_bigrams(text) & _bigrams(quote)) < 1:
                failures.append('no_overlap')
    return failures


def check_verdict(answers: list[dict], reason: str) -> list[str]:
    """The model's reason must name every answer; otherwise the verdict is not decidable."""
    failures: list[str] = []
    text = (reason or '').strip()
    if len(text) < 15:
        failures.append('reason_too_short')
    lowered = text.lower()
    for index, item in enumerate(answers):
        marker = str(index + 1)
        covered = re.search(rf'(?<!\d){marker}(?!\d)', text) is not None
        if not covered:
            tokens = _words(str(item.get('answer', ''))) | _words(str(item.get('question', '')))
            covered = bool(tokens & _words(lowered))
        if not covered:
            failures.append(f'missing_cover[{index}]')
    return failures


def warnings(question: str, answer: str, quote: str) -> list[str]:
    """Soft signals kept in the trace but not used to reject."""
    flags = []
    text = _normal(answer)
    if text and _normal(quote) and (text == _normal(quote) or text in _normal(quote)):
        flags.append('copies_quote')
    return flags
