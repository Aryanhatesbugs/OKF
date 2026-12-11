#!/usr/bin/env python3
"""Tiny OKF demo: load a bundle, find matching concepts, follow their links.

Usage:
    python3 ask.py "how much leave for a medical reason"

It prints the context an LLM would receive. It does not call a model.
"""
import os
import re
import sys
from pathlib import Path

BUNDLE = Path(__file__).parent / "bundle"
LINK = re.compile(r"\]\(([^)]+\.md)\)")


def parse(path):
    """Split a file into its YAML-style frontmatter (key: value lines) and body."""
    text = path.read_text(encoding="utf-8")
    meta, body = {}, text
    match = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if match:
        for line in match.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip()
        body = match.group(2)
    return meta, body.strip()


def load(bundle):
    concepts = {}
    for path in sorted(bundle.rglob("*.md")):
        rel = path.relative_to(bundle).as_posix()
        meta, body = parse(path)
        if "type" not in meta:
            print(f"warning: {rel} has no 'type' field", file=sys.stderr)
        concepts[rel] = {"meta": meta, "body": body}
    return concepts


def search(concepts, question):
    """Rank concepts by how many question words appear in their title, description or tags."""
    words = {w for w in re.findall(r"[a-z]+", question.lower()) if len(w) > 2}
    scored = []
    for rel, concept in concepts.items():
        if rel == "index.md":
            continue
        meta = concept["meta"]
        text = " ".join(meta.get(k, "") for k in ("title", "description", "tags")).lower()
        score = sum(1 for w in words if w in text)
        if score:
            scored.append((score, rel))
    return [rel for _, rel in sorted(scored, reverse=True)]


def expand(concepts, hits):
    """Add every concept reachable by following links from the hits."""
    seen, order = set(), []

    def visit(rel):
        if rel in seen or rel not in concepts:
            return
        seen.add(rel)
        order.append(rel)
        for link in LINK.findall(concepts[rel]["body"]):
            visit(os.path.normpath(os.path.join(os.path.dirname(rel), link)).replace(os.sep, "/"))

    for rel in hits:
        visit(rel)
    return order


def main():
    question = " ".join(sys.argv[1:]) or input("Question: ")
    concepts = load(BUNDLE)
    hits = search(concepts, question)
    if not hits:
        print("No matching concepts. A RAG fallback would run here.")
        return
    chosen = expand(concepts, hits[:2])
    print(f"Concepts used: {', '.join(chosen)}\n")
    for rel in chosen:
        concept = concepts[rel]
        print(f"## {concept['meta'].get('title', rel)} ({rel})")
        print(concept["body"], "\n")
    print("The text above is what would be passed to the model along with the question.")


if __name__ == "__main__":
    main()
