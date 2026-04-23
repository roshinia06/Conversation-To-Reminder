"""
nlp_pipeline.py - Hybrid two-phase NLP pipeline.

Phase 1: spaCy rule-based candidate extraction (high recall)
         - dependency parsing to find commitment verbs
         - dateparser for datetime normalisation

Phase 2: HuggingFace zero-shot classification (high precision)
         - facebook/bart-large-mnli used as zero-shot classifier
         - Labels: ["commitment", "not a commitment"]
         - 75% confidence threshold
"""

import re
from datetime import datetime
from typing import Any

import dateparser
import spacy
from transformers import pipeline

# ─────────────────────────────────────────────────────────────────────────────
# Model loading  (happens once at import time)
# ─────────────────────────────────────────────────────────────────────────────

print("[nlp] Loading spaCy en_core_web_sm...")
try:
    _nlp = spacy.load("en_core_web_sm")
except OSError:
    raise RuntimeError(
        "spaCy model not found. Run: python -m spacy download en_core_web_sm"
    )
print("[nlp] spaCy ready.")

print("[nlp] Loading zero-shot classifier (facebook/bart-large-mnli ~400 MB first run)...")
_classifier = pipeline(
    "zero-shot-classification",
    model="facebook/bart-large-mnli",
    device=-1,          # CPU only
)
print("[nlp] Zero-shot classifier ready.")

# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

COMMITMENT_VERBS = {
    "call", "meet", "submit", "schedule", "send", "finish", "complete",
    "attend", "book", "email", "remind", "pick", "drop", "pay", "buy",
    "visit", "fix", "deliver", "prepare", "review", "update", "register",
    "write", "reply", "follow", "check", "confirm", "cancel", "file",
    "upload", "download", "share", "contact", "arrange", "handle",
}

CANDIDATE_LABELS = ["commitment", "not a commitment"]
CONFIDENCE_THRESHOLD = 0.75

# dateparser settings: prefer future dates
_DATE_SETTINGS = {
    "PREFER_DATES_FROM": "future",
    "RETURN_AS_TIMEZONE_AWARE": False,
}


# ─────────────────────────────────────────────────────────────────────────────
# Phase 1: Rule-based candidate extraction
# ─────────────────────────────────────────────────────────────────────────────

def _extract_datetime(sentence: str) -> str | None:
    """
    Try to extract a normalised datetime from a sentence using dateparser.
    Returns ISO-8601 string or None.
    """
    now = datetime.now()
    parsed = dateparser.parse(sentence, settings=_DATE_SETTINGS)
    if parsed and parsed > now:
        return parsed.isoformat()
    # Try a second pass on sub-phrases that look date-like
    # Match more complex phrases first so we don't accidentally match just "tomorrow" and lose the time
    time_patterns = [
        # Day + Time (e.g. "tomorrow at 3 p.m.")
        r'\b(?:today|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\s+(?:at\s+)?(?:by\s+)?\d+(?:[:.]\d+)?\s*(?:a\.?m\.?|p\.?m\.?)?(?:\b|\s|$)',
        # Time + Day (e.g. "at 3 p.m. tomorrow")
        r'\b(?:at\s+)?(?:by\s+)?\d+(?:[:.]\d+)?\s*(?:a\.?m\.?|p\.?m\.?)?\s+(?:today|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b',
        # Just Day
        r'\b(today|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b',
        # Just Time with at/by prefix
        r'\b(?:at|by)\s+\d+(?:[:.]\d+)?\s*(?:a\.?m\.?|p\.?m\.?)?(?:\b|\s|$)',
        # Just Time
        r'\b\d+(?:[:.]\d+)?\s*(?:a\.?m\.?|p\.?m\.?)(?:\b|\s|$)',
    ]
    for pat in time_patterns:
        m = re.search(pat, sentence, re.IGNORECASE)
        if m:
            parsed = dateparser.parse(m.group(), settings=_DATE_SETTINGS)
            if parsed and parsed > now:
                return parsed.isoformat()
    return None


def _candidate_task_name(verb_token) -> str:
    """
    Build a concise task name from the specific verb + its direct object.
    """
    # Collect root verb + its direct/indirect objects + compound nouns
    parts = [verb_token.lemma_]
    for child in verb_token.children:
        if child.dep_ in ("dobj", "attr", "pobj", "xcomp", "prep"):
            subtree = " ".join(t.text for t in child.subtree)
            parts.append(subtree)
            break  # only first object

    task = " ".join(parts).strip()
    return task[0].upper() + task[1:] if task else verb_token.text

def phase1_extract_candidates(transcript: str) -> list[dict[str, Any]]:
    """
    Phase 1 — Rule-based extraction.
    Returns list of candidates:
      { sentence, task_name, due_datetime, verb }
    """
    doc = _nlp(transcript)
    candidates = []

    for sent in doc.sents:
        # Find all commitment verbs in the sentence
        commitment_verbs = [
            token for token in sent
            if token.pos_ == "VERB" and token.lemma_.lower() in COMMITMENT_VERBS
        ]

        # Process each verb independently as its own task candidate
        for verb_token in commitment_verbs:
            # We want to use the subtree of the verb to look for times, 
            # so we only capture the context relevant to this specific action
            # rather than the whole sentence that might contain multiple times.
            subtree_tokens = sorted(list(verb_token.subtree), key=lambda x: x.i)
            clause_text = " ".join(t.text for t in subtree_tokens).strip()

            due_dt = _extract_datetime(clause_text)
            task_name = _candidate_task_name(verb_token)
            
            # Use clause_text as the 'sentence' to give the zero-shot classifier
            # a focused sentence without the other tasks confusing it.
            candidates.append({
                "sentence": clause_text,
                "task_name": task_name,
                "due_datetime": due_dt,
                "verb": verb_token.lemma_.lower(),
            })

    return candidates


# ─────────────────────────────────────────────────────────────────────────────
# Phase 2: Zero-shot semantic disambiguation
# ─────────────────────────────────────────────────────────────────────────────

def phase2_classify(candidates: list[dict]) -> list[dict]:
    """
    Phase 2 — Zero-shot classification.
    Filters candidates to those with commitment score >= CONFIDENCE_THRESHOLD.
    Returns enriched list with 'confidence' field added.
    """
    if not candidates:
        return []

    sentences = [c["sentence"] for c in candidates]

    results = _classifier(
        sentences,
        candidate_labels=CANDIDATE_LABELS,
        multi_label=False,
    )

    # _classifier returns a dict when single input, list of dicts for batch
    if isinstance(results, dict):
        results = [results]

    confirmed = []
    for candidate, result in zip(candidates, results):
        # result["labels"][0] is the top label
        top_label = result["labels"][0]
        top_score = result["scores"][0]

        if top_label == "commitment" and top_score >= CONFIDENCE_THRESHOLD:
            confirmed.append({
                **candidate,
                "confidence": round(top_score, 4),
            })

    return confirmed


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def run_pipeline(transcript: str) -> list[dict]:
    """
    Run the full two-phase NLP pipeline on `transcript`.
    Returns a list of confirmed commitment tasks, each with:
      task_name, due_datetime (ISO str or None), confidence, sentence, verb
    """
    print("[nlp] Phase 1: extracting candidates...")
    candidates = phase1_extract_candidates(transcript)
    print(f"[nlp] Phase 1 found {len(candidates)} candidate(s).")

    print("[nlp] Phase 2: semantic classification...")
    confirmed = phase2_classify(candidates)
    print(f"[nlp] Phase 2 confirmed {len(confirmed)} task(s).")

    return confirmed
