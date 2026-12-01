"""Frozen Strict and Normalized EM / token F1."""
import unicodedata
from collections import Counter

from context_only import nfc


def norm(text, punctuation=False):
    text = nfc(text).lower()
    if punctuation:
        text = "".join(" " if unicodedata.category(c).startswith("P") else c for c in text)
    return " ".join(text.split())


def scores(pred, golds, punctuation=False):
    p = norm(pred, punctuation)
    pt = p.split()
    out = []
    for answer in golds:
        g = norm(answer, punctuation)
        gt = g.split()
        common = sum((Counter(pt) & Counter(gt)).values())
        f1 = 2 * common / (len(pt) + len(gt)) if pt or gt else 1.0
        out.append((int(p == g), f1))
    return tuple(map(max, zip(*out)))
