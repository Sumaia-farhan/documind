import re

LABEL = re.compile(r"\[(S\d{1,3})\]")


def validate_citations(answer: str, known_labels: set[str]) -> tuple[str, list[str]]:
    """Drop citation labels the server never issued; return cleaned text and the valid labels in order."""
    valid: list[str] = []

    def keep(match: re.Match) -> str:
        label = match.group(1)
        if label in known_labels:
            if label not in valid:
                valid.append(label)
            return match.group(0)
        return ""  # fabricated citation: remove it rather than show a fake source

    cleaned = LABEL.sub(keep, answer)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip(), valid
