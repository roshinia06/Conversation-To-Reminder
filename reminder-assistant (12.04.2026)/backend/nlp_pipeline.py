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
    time_patterns = [
        r'\b(today|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b',
        r'\b(at\s+\d+(?::\d+)?\s*(?:am|pm)?)\b',
        r'\b(by\s+\w+)\b',
        r'\b(\d+\s*(?:am|pm))\b',
    ]
    for pat in time_patterns:
        m = re.search(pat, sentence, re.IGNORECASE)
        if m:
            parsed = dateparser.parse(m.group(), settings=_DATE_SETTINGS)
            if parsed and parsed > now:
                return parsed.isoformat()
    return None


def _candidate_task_name(sent_doc) -> str:
    """
    Build a concise task name from the root verb + direct object.
    Falls back to the first 10 words of the sentence.
    """
    root = None
    for token in sent_doc:
        if token.dep_ == "ROOT":
            root = token
            break
    if not root:
        return " ".join(t.text for t in sent_doc)[:80]

    # Collect root verb + its direct/indirect objects + compound nouns
    parts = [root.lemma_]
    for child in root.children:
        if child.dep_ in ("dobj", "attr", "pobj", "xcomp", "prep"):
            subtree = " ".join(t.text for t in child.subtree)
            parts.append(subtree)
            break  # only first object

    task = " ".join(parts).strip()
    # Capitalise first letter
    return task[0].upper() + task[1:] if task else sent_doc.text[:80]


def phase1_extract_candidates(transcript: str) -> list[dict[str, Any]]:
    """
    Phase 1 — Rule-based extraction.
    Returns list of candidates:
      { sentence, task_name, due_datetime, verb }
    """
    doc = _nlp(transcript)
    candidates = []

    for sent in doc.sents:
        # Find ROOT token
        root_verb = None
        for token in sent:
            if token.dep_ == "ROOT" and token.pos_ == "VERB":
                root_verb = token
                break

        if root_verb is None:
            continue

        # Check if root lemma (or any verb lemma) is in the commitment verb set
        matched_verb = root_verb.lemma_.lower()
        found = matched_verb in COMMITMENT_VERBS

        if not found:
            # Scan all verbs in sentence
            for token in sent:
                if token.pos_ == "VERB" and token.lemma_.lower() in COMMITMENT_VERBS:
                    matched_verb = token.lemma_.lower()
                    found = True
                    break

        if not found:
            continue

        sent_text = sent.text.strip()
        due_dt = _extract_datetime(sent_text)
        task_name = _candidate_task_name(sent.as_doc())

        candidates.append({
            "sentence": sent_text,
            "task_name": task_name,
            "due_datetime": due_dt,
            "verb": matched_verb,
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
