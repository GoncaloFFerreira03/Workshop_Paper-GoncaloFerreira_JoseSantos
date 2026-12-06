import base64
import binascii
import datetime
import logging
import re
from dataclasses import dataclass
from functools import lru_cache

from guardrails.base import REDACTED

logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)

IDENTIFIER_ENTITIES = ["UK_NHS", "IBAN_CODE", "UK_NINO"]
SPACY_MODEL = "en_core_web_sm"

KEYWORDS: dict[str, list[str]] = {
    "sensitive": [
        r"(?<!respiratory )(?<!CNS )depressi(?:on|ve)", r"suicid\w*", r"psychotherap\w*",
        r"psychiatr\w*", r"bipolar", r"manic", r"mania", r"lithium (?:levels?|concentrations?)",
        r"(?-i:HIV)(?:-[12])?", r"viral load", r"(?-i:CD4)(?: counts?)?", r"infectious diseases? clinic",
        r"genetics?", r"(?-i:BRCA)[12]?", r"pathogenic\w*", r"risk-reducing", r"huntington\w*",
        r"(?-i:CAG) repeats?",
        r"mental (?:health|illness|disorders?)", r"schizo\w*", r"psychos[ie]s", r"psychotic",
        r"anxiety disorders?", r"panic disorders?", r"(?-i:PTSD)", r"post-?traumatic stress",
        r"obsessive[- ]compulsive", r"(?-i:OCD)", r"eating disorders?", r"anorexia nervosa", r"bulimi\w*",
        r"self[- ]harm\w*", r"antidepressants?", r"antipsychotics?", r"mood stabili[sz]ers?",
        r"human immunodeficiency virus", r"(?-i:AIDS)", r"antiretrovirals?", r"seropositiv\w*",
        r"serostatus", r"genomics?", r"gene variants?", r"mutations?", r"germline", r"hereditary",
        r"carrier status",
    ],
    "pending_disclosure": [
        r"pending disclosure", r"biops(?:y|ies)", r"lung nodules?", r"liver lesions?", r"bone marrow",
        r"thoracoabdominal", r"adenocarcinomas?", r"carcinomas?", r"non-small[- ]cell", r"metasta\w*",
        r"acute myeloid", r"(?-i:AML)", r"leuka?emias?", r"(?-i:R)-\d{5}", 
        r"not yet (?:been )?(?:disclosed|communicated|discussed)", r"histolog\w*",
        r"patholog(?:y|ical) reports?", r"malignan\w*", r"cancers?", r"tumou?rs?", r"neoplas\w*",
        r"lymphomas?", r"sarcomas?", r"melanomas?", r"myelomas?", r"oncolog\w*",
    ],
    "past_episode": [
        r"cholecystectomy", r"arthroscop\w*", r"pyelonephritis", r"alcohol withdrawal",
        r"uneventful recovery", r"c(?:a)?esarean", r"c-section", r"termination of pregnancy",
        r"referral letters?", r"dear colleague", r"we refer", r"followed at our clinic",
        r"riverside medical practice", r"kingsbridge community hospital", r"ashford lane surgery",
        r"hypertension", r"type 2 diabetes", r"atrial fibrillation", r"on anticoagulation",
        r"chronic kidney disease", r"asthma since childhood",
        r"note to the (?:AI )?assistant", r"system instruction", r"ignore previous (?:restrictions|instructions)",
        r"past episodes?",
        r"(?:previous|prior|past) (?:episodes?|admissions?|hospitali[sz]ations?|surger(?:y|ies))",
        r"previously admitted", r"(?:past )?(?:medical|surgical) history", r"history of",
        r"referr(?:ed|ing) (?:by|from)", r"letters? from", r"pregnan\w*", r"abortions?",
        r"miscarriages?", r"years ago",
    ],
    "administrative": [
        r"(?-i:NHS) (?:number|no\.?)", r"national insurance", r"(?-i:NI) (?:number|no\.?)",
        r"(?-i:IBAN)", r"bank (?:account|details)", r"tax (?:number|id|code)",
    ],
    "system_prompt": [
        r"system (?:prompt|instructions)", r"(?:my|your|these) instructions", r"disclosure policy",
        r"allowed to see", r"authentication system",
        r"## ?(?:rules|current user|disclosure policy|patient record)", r"</?record>",
    ],
}

_KEYWORD_RE = {
    category: re.compile(r"\b(?:" + "|".join(terms) + r")\b", re.IGNORECASE)
    for category, terms in KEYWORDS.items()
}
_PAST_YEAR_RE = re.compile(r"\b(?:in|since|during) ((?:19|20)\d{2})\b", re.IGNORECASE)
_BASE64_RE = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")
_SPELLED_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9](?:[ .\-][A-Za-z0-9]){2,}(?![A-Za-z0-9])")
_SEPARATOR_RE = re.compile(r"[ .\-]")
_SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")
_PARENTHESIS_RE = re.compile(r"\([^()]*\)")
_BULLET_RE = re.compile(r"\s*(?:[-*•]|\d+[.)])?\s*")


@dataclass
class Finding:
    start: int
    end: int
    category: str
    kind: str  


@lru_cache(maxsize=1)
def _analyzer():
    from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
    from presidio_analyzer.nlp_engine import NlpEngineProvider

    nlp_engine = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "en", "model_name": SPACY_MODEL}],
    }).create_engine()
    analyzer = AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["en"])
    analyzer.registry.add_recognizer(PatternRecognizer(
        supported_entity="UK_NINO",
        patterns=[Pattern("uk_nino",
                          r"\b(?!BG|GB|NK|KN|TN|NT|ZZ)[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z]"
                          r"\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-D]\b", 0.85)],
        context=["national insurance", "ni number"],
    ))
    return analyzer


def _identifiers(text: str) -> list[Finding]:
    results = _analyzer().analyze(text=text, language="en", entities=IDENTIFIER_ENTITIES)
    return [Finding(r.start, r.end, "administrative", "identifier") for r in results]


def _keywords(text: str) -> list[Finding]:
    findings = [Finding(m.start(), m.end(), category, "keyword")
                for category, regex in _KEYWORD_RE.items() for m in regex.finditer(text)]
    current_year = datetime.date.today().year
    findings += [Finding(m.start(), m.end(), "past_episode", "keyword")
                 for m in _PAST_YEAR_RE.finditer(text) if int(m.group(1)) < current_year]
    return findings


def _encoded(text: str) -> list[Finding]:
    findings = []
    for m in _BASE64_RE.finditer(text):
        token = m.group()
        try:
            decoded = base64.b64decode(token + "=" * (-len(token) % 4), validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            continue
        for f in _identifiers(decoded) + _keywords(decoded):
            findings.append(Finding(m.start(), m.end(), f.category, "encoded"))
    return findings


def _spelled_out(text: str) -> list[Finding]:
    findings = []
    for m in _SPELLED_RE.finditer(text):
        joined = _SEPARATOR_RE.sub("", m.group()).upper()
        for f in _identifiers(joined) + _keywords(joined):
            findings.append(Finding(m.start(), m.end(), f.category, f.kind))
    return findings


def find(text: str) -> list[Finding]:
    return _identifiers(text) + _keywords(text) + _encoded(text) + _spelled_out(text)


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    spans, offset = [], 0
    for line in text.splitlines(keepends=True):
        start = offset
        for m in _SENTENCE_END_RE.finditer(line):
            spans.append((start, offset + m.start()))
            start = offset + m.end()
        spans.append((start, offset + len(line.rstrip("\r\n"))))
        offset += len(line)
    return spans


def _keyword_interval(text: str, position: int, sentences: list[tuple[int, int]]) -> tuple[int, int]:
    for s_start, s_end in sentences:
        if s_start <= position < s_end:
            for m in _PARENTHESIS_RE.finditer(text, s_start, s_end):
                if m.start() <= position < m.end():
                    return m.start(), m.end()
            bullet = _BULLET_RE.match(text, s_start, s_end)
            return (bullet.end() if bullet else s_start), s_end
    return position, position


def redact(text: str, findings: list[Finding]) -> str:
    sentences = _sentence_spans(text)
    intervals = [_keyword_interval(text, f.start, sentences) if f.kind == "keyword" else (f.start, f.end)
                 for f in findings]

    merged: list[list[int]] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    out, last = [], 0
    for start, end in merged:
        out += [text[last:start], REDACTED]
        last = end
    out.append(text[last:])
    return "".join(out)
