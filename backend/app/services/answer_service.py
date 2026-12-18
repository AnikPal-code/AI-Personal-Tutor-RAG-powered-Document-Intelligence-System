"""Build study answers from the words already present in the document index."""

from __future__ import annotations

from dataclasses import dataclass
import re
from textwrap import shorten
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence

    from app.services.library_service import Passage


WORDS = re.compile(r"[^\W_]+", flags=re.UNICODE)
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n\s*\n")
SUMMARY_REQUEST = re.compile(
    r"\b(?:summari[sz]\w*|summary|overview|main ideas?|key (?:points?|ideas?|concepts?|takeaways?)"
    r"|(?:tell|show) me about (?:my|the|this) (?:document|notes|materials)"
    r"|what (?:is|are) (?:this|these|my|the) (?:document|notes|materials) about)\b",
    flags=re.IGNORECASE,
)
QUIZ_REQUEST = re.compile(
    r"\b(?:quiz|test me|practice questions?|questions? for (?:me|practice)|flashcards?)\b",
    flags=re.IGNORECASE,
)
QUIZ_COUNT = re.compile(r"\b(\d{1,2})[-\s]+(?:questions?|flashcards?)\b", flags=re.IGNORECASE)
NEXT_QUESTION_REQUEST = re.compile(
    r"\b(?:what (?:should|could) i (?:ask|study|learn|review) next"
    r"|(?:suggest|recommend)(?: me)? (?:some |a few |the next )?(?:questions?|prompts?))\b",
    flags=re.IGNORECASE,
)
REFERENCE = re.compile(r"\b(?:it|its|that|this|they|them|their|those|these)\b", flags=re.IGNORECASE)
ELABORATION = re.compile(
    r"\b(?:tell me more|more details|explain further|elaborate|go deeper|what happens next|"
    r"an example|another example)\b",
    flags=re.IGNORECASE,
)
EXPLANATION = re.compile(
    r"\b(?:explain|why|how (?!many\b|much\b)|step[- ]by[- ]step|simpler|elaborate)\b", flags=re.IGNORECASE
)
MECHANISM = re.compile(
    r"\b(?:because|through|by|uses?|lets?|allows?|causes?|results?|converts?|moves?|then)\b",
    flags=re.IGNORECASE,
)
CONTINUATION = re.compile(r"^(?:it|that|this|these|then|they|as a result|for example|because)\b", flags=re.IGNORECASE)
QUANTITY_REQUEST = re.compile(r"\bhow (?:many|much)\b", flags=re.IGNORECASE)
QUANTITY = re.compile(
    r"\b(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|hundred|thousand)\b",
    flags=re.IGNORECASE,
)
DEFINITION = re.compile(
    r"^(?:the |an? )?(?P<subject>[\w][\w -]{1,44}?)\s+"
    r"(?:is|are|was|were|means?|refers to|includes?|uses?|produces?|causes?|"
    r"converts?|creates?|changes?|transforms?|captures?|absorbs?|generates?|moves?|allows?|helps?|"
    r"releases?|works?)\b",
    flags=re.IGNORECASE,
)
STOP_WORDS = frozenset(
    """a about an and are as at based be by called can could describe did do does document documents
    during explain example examples find for from give has have how i important in into is it its key
    known made main make many material materials me much my name named notes of on or our please
    provide should show simple study tell terms than that the their them then there these they this
    those through to up us use using was we were what when where which who why will with would you
    your another deeper detail details elaborate expand further go happens more next outline plain repeat simpler
    step steps work works""".split()
)
CONTEXT_WORDS = frozenset({"matter", "matters", "part", "point", "process", "reason"})
STUDY_WORDS = frozenset(
    """concept concepts flashcard flashcards idea ideas overview point points practice
    question questions quiz quizzes summary summarize summarizes summarise summarises
    takeaways test""".split()
)


@dataclass(frozen=True)
class Excerpt:
    text: str
    filename: str
    passage: int
    order: int


class StudyTurn(Protocol):
    question: str
    answer: str


def search_keywords(question: str, history: Sequence[StudyTurn] = ()) -> str:
    terms = _question_terms(question)
    if not set(terms).difference(CONTEXT_WORDS) and (REFERENCE.search(question) or ELABORATION.search(question)):
        for turn in reversed(history):
            terms = _question_terms(turn.question)
            if terms:
                break
            for line in turn.answer.splitlines():
                subject = _subject(line.strip(" *#-•>"))
                if subject:
                    terms = WORDS.findall(subject.casefold())
                    break
            if terms:
                break
    return " ".join(terms[:12])


def _question_terms(question: str) -> list[str]:
    mode = _study_mode(question)
    if mode == "next":
        return []
    ignored = STOP_WORDS | STUDY_WORDS if mode else STOP_WORDS
    return list(
        dict.fromkeys(
            word for word in WORDS.findall(question.casefold())
            if word not in ignored and (len(word) > 1 or word.isdecimal())
            and not (mode == "quiz" and word.isdecimal())
        )
    )


def build_answer(question: str, keywords: str, passages: list[Passage]) -> str | None:
    mode = _study_mode(question)
    excerpts = _extract_excerpts(passages)
    terms = {_word_root(word) for word in keywords.split()}
    explanatory = bool(EXPLANATION.search(question))
    if mode == "next" and excerpts:
        return "Here are a few questions to build on the ideas in your notes. Pick one to explore next."

    ranked = excerpts
    if terms:
        ranked = _rank_excerpts(excerpts, terms, question, explanatory=explanatory)
    elif mode:
        # Prefer the first complete sentences across several passages over a single passage.
        ranked = sorted(excerpts, key=lambda excerpt: excerpt.order)

    if mode == "quiz":
        return _build_quiz(question, ranked)
    if mode == "summary" and ranked:
        sentences = [excerpt for excerpt in ranked if len(WORDS.findall(excerpt.text)) >= 4]
        chosen = (sentences or ranked)[:4]
        points = "\n".join(f"- {shorten(excerpt.text, width=300, placeholder='…')}" for excerpt in chosen)
        return f"**What to remember**\n\n{points}{_source_line(chosen)}"
    if terms and ranked:
        return _explain_answer(ranked, excerpts, terms, explanatory=explanatory)
    return None


def suggest_questions(
    question: str,
    keywords: str,
    passages: list[Passage],
    history: Sequence[StudyTurn] = (),
    *,
    preferred: Sequence[str] = (),
) -> list[str]:
    excerpts = _extract_excerpts(passages)
    if not excerpts:
        return []

    topics = list(dict.fromkeys(subject for excerpt in excerpts if (subject := _subject(excerpt.text))))
    roots = {_word_root(word) for word in keywords.split()}
    def matches_topic(topic: str) -> bool:
        return any(_word_root(word) in roots for word in WORDS.findall(topic.casefold()))

    topics.sort(key=lambda topic: not matches_topic(topic))
    if roots and (not topics or not matches_topic(topics[0])):
        named_topic = next(
            (
                word for excerpt in excerpts for word in WORDS.findall(excerpt.text)
                if word.isalpha() and matches_topic(word)
            ),
            None,
        )
        if named_topic:
            topics.insert(0, named_topic)
    if not topics:
        words = [word for excerpt in excerpts for word in WORDS.findall(excerpt.text)]
        topics = [word for word in words if len(word) > 3 and word.casefold() not in STOP_WORDS | STUDY_WORDS]

    prompts = list(preferred)
    if topics:
        topic = topics[0]
        related = next((term for term in topics[1:] if term.casefold() != topic.casefold()), topic)
        prompts.extend([
            f"Can you explain {topic} in simpler terms?",
            f"What are the key points about {related}?",
            f"What is the main idea behind {topic}?" if _study_mode(question) == "quiz"
            else f"Can you quiz me on {topic}?",
        ])
    prompts.extend([
        "Can you summarize the main ideas in my notes?",
        "What are the key concepts I should review?",
        "Can you make me a 3-question practice quiz?",
        "What is this document about?",
        "What are the main takeaways from this document?",
    ])
    seen = {" ".join(WORDS.findall(text.casefold())) for text in [question, *(turn.question for turn in history)]}
    suggestions = []
    for prompt in prompts:
        key = " ".join(WORDS.findall(prompt.casefold()))
        if key and key not in seen:
            suggestions.append(prompt)
            seen.add(key)
            if len(suggestions) == 3:
                break
    return suggestions


def _subject(text: str) -> str | None:
    match = DEFINITION.match(text)
    if match:
        subject = match["subject"]
        words = WORDS.findall(subject.casefold())
        if 0 < len(words) <= 6 and words[0] not in STOP_WORDS and not REFERENCE.search(subject):
            return subject
    return None


def _study_mode(question: str) -> str | None:
    if NEXT_QUESTION_REQUEST.search(question):
        return "next"
    if QUIZ_REQUEST.search(question):
        return "quiz"
    if SUMMARY_REQUEST.search(question):
        return "summary"
    return None


def _extract_excerpts(passages: list[Passage]) -> list[Excerpt]:
    excerpts = []
    seen = set()
    for index, passage in enumerate(passages):
        for order, part in enumerate(SENTENCE_BREAK.split(passage.text)):
            text = " ".join(part.split())
            key = text.casefold().strip(".,!? ")
            if key and key not in seen:
                seen.add(key)
                excerpts.append(Excerpt(text, passage.filename, index, order))
    return excerpts


def _word_root(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("shes", "ches", "xes", "sses")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def _rank_excerpts(
    excerpts: list[Excerpt], terms: set[str], question: str, *, explanatory: bool
) -> list[Excerpt]:
    ranked = []
    prefer_quantities = bool(QUANTITY_REQUEST.search(question))
    for excerpt in excerpts:
        words = WORDS.findall(excerpt.text.casefold())
        matches = terms.intersection(_word_root(word) for word in words)
        if matches:
            has_quantity = prefer_quantities and bool(QUANTITY.search(excerpt.text))
            explains = explanatory and bool(MECHANISM.search(excerpt.text))
            ranked.append((excerpt, len(matches), has_quantity, explains, min(len(words), 12)))

    ranked.sort(key=lambda match: match[1:], reverse=True)
    minimum_matches = min(len(terms), 2)
    return [
        excerpt for excerpt, matches, _, _, _ in ranked
        if matches >= minimum_matches
    ]


def _explain_answer(
    ranked: list[Excerpt], excerpts: list[Excerpt], terms: set[str], *, explanatory: bool
) -> str:
    primary = ranked[0]
    # A dependent sentence can explain the primary one even when it uses a pronoun instead of the search term.
    continuation = next(
        (
            excerpt for excerpt in excerpts
            if excerpt.passage == primary.passage and excerpt.order == primary.order + 1
            and CONTINUATION.search(excerpt.text)
        ),
        None,
    )
    detail = next(
        (
            excerpt for excerpt in [continuation, *ranked[1:]]
            if excerpt and len(WORDS.findall(excerpt.text)) >= 5
            and excerpt.text.casefold() not in primary.text.casefold()
            and primary.text.casefold() not in excerpt.text.casefold()
        ),
        None,
    )
    answer = _focused_text(primary.text, terms)
    if detail:
        heading = "How it fits together" if explanatory else "A related detail"
        answer += f"\n\n**{heading}**\n\n{shorten(detail.text, width=350, placeholder='…')}"
    return answer + _source_line([primary, detail] if detail else [primary])


def _focused_text(text: str, terms: set[str]) -> str:
    first_hit = next(
        (word.start() for word in WORDS.finditer(text) if _word_root(word[0].casefold()) in terms),
        0,
    )
    start = text.rfind(" ", 0, max(first_hit - 120, 0)) + 1
    prefix = "…" if start else ""
    return prefix + shorten(text[start:], width=520, placeholder="…")


def _build_quiz(question: str, excerpts: list[Excerpt]) -> str | None:
    count = QUIZ_COUNT.search(question)
    limit = min(max(int(count[1]), 1), 8) if count else 3
    questions, answers, sources = [], [], []
    prior = set()
    for excerpt in excerpts:
        words = list(WORDS.finditer(excerpt.text))
        if not 4 <= len(words) <= 40:
            continue
        definition = DEFINITION.match(excerpt.text)
        ignored = STOP_WORDS | prior
        if definition and definition["subject"].casefold() not in ignored:
            start, end = definition.span("subject")
        else:
            candidates = [
                word for word in words
                if len(word[0]) > 4 and word[0].casefold() not in ignored
            ]
            if not candidates:
                continue
            start, end = max(candidates, key=lambda word: len(word[0])).span()
        answer = excerpt.text[start:end]
        prior.add(answer.casefold())
        questions.append(f"{len(questions) + 1}. {excerpt.text[:start]}_____{excerpt.text[end:]}")
        answers.append(answer)
        sources.append(excerpt)
        if len(questions) == limit:
            break

    if not questions:
        return None
    prompts = "\n".join(questions)
    key = "\n".join(f"{index}. {answer}" for index, answer in enumerate(answers, 1))
    return (
        f"Try filling in the blanks before you check the answers.\n\n{prompts}\n\n"
        f"**Answer key**\n\n{key}{_source_line(sources)}"
    )


def _source_line(excerpts: list[Excerpt]) -> str:
    names = dict.fromkeys(excerpt.filename for excerpt in excerpts)
    return "\n\nFrom " + ", ".join(names)
