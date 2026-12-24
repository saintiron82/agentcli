"""Neutralize CLI file-attachment syntax in untrusted prompt text.

Claude Code attaches the contents of any ``@<path>`` it finds in a prompt
before the model runs. This happens even with every tool disabled
(``--tools ""``) and under ``--safe-mode`` (verified on Claude Code 2.1.356).
A service that forwards outside text to the CLI therefore lets that text read
files on the server. Replacing ``@`` with the full-width ``＠`` (U+FF20) stops
the attachment; :func:`restore_at` turns the replacement back in answers so
e-mail addresses read normally.
"""

AT = "@"
AT_REPLACEMENT = "\uff20"


def neutralize_at(text: str) -> str:
    """Replace every ``@`` so the CLI cannot treat it as a file attachment."""
    return text.replace(AT, AT_REPLACEMENT) if text else text


def restore_at(text: str) -> str:
    """Undo :func:`neutralize_at` in model output (e.g. e-mail addresses)."""
    return text.replace(AT_REPLACEMENT, AT) if text else text
