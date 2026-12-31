#!/usr/bin/env python3
"""Reject unmarked interface literals in Dashboard's HTML template sources."""

import re
from html.parser import HTMLParser
from pathlib import Path

TRANSLATION_BLOCK = re.compile(
    r"{%\s*(?:blocktranslate|blocktrans)\b.*?%}.*?{%\s*(?:endblocktranslate|endblocktrans)\s*%}",
    re.S,
)
DJANGO_TOKEN = re.compile(r"{%.*?%}|{{.*?}}|{#.*?#}", re.S)
BRAND_TEXT = {"NANDE", "RU", "EN", "NANDE · 400", "NANDE · 403", "NANDE · 404", "NANDE · 500"}
LANGUAGE_NAMES = {"English", "Русский"}


class InterfaceLiterals(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.unmarked = []

    def check(self, text, exempt):
        text = " ".join((text or "").split())
        if text not in exempt and any(char.isalpha() for char in text):
            self.unmarked.append((self.getpos()[0], text))

    def handle_data(self, data):
        self.check(data, BRAND_TEXT)

    def handle_starttag(self, _tag, attrs):
        for name, value in attrs:
            if name in {"aria-label", "placeholder", "alt", "title"}:
                self.check(value, LANGUAGE_NAMES)


def main():
    root = Path(__file__).resolve().parent.parent
    paths = sorted((root / "templates").rglob("*.html"))
    failures = []
    for path in paths:
        source = path.read_text(encoding="utf-8")
        # Remove whole translation blocks before stripping template tokens;
        # this leaves only fixed, untranslated source text and attributes.
        scrubbed = TRANSLATION_BLOCK.sub("", source)
        scrubbed = DJANGO_TOKEN.sub("", scrubbed)
        parser = InterfaceLiterals()
        parser.feed(scrubbed)
        failures.extend(
            f"{path.relative_to(root)}:{line}: {literal!r}" for line, literal in parser.unmarked
        )
    if failures:
        raise SystemExit("Unmarked fixed UI strings:\n" + "\n".join(failures))
    print(f"Template literal coverage: {len(paths)}/{len(paths)} files, zero unmarked fixed UI strings")


if __name__ == "__main__":
    main()
