"""Frozen VNAB context-only reader. Only the context is needed."""
import re
import unicodedata


def nfc(text):
    return unicodedata.normalize("NFC", text)


def context_reader(context):
    """Return the first designation after the fixed cue, using context only."""
    cue = "co\u0301 te\u0302n go\u0323i la\u0300"
    text = nfc(context)
    pattern = re.escape(nfc(cue)).replace(r"\ ", r"\s+")
    match = re.search(pattern + r"\s+([^.;\n]+)", text, re.IGNORECASE)
    return match.group(1).strip() if match else ""
