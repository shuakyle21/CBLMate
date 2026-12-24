import re


def normalize(term: str) -> str:
    clean_term = re.sub(r"\b(the|a|an)\b", "", term.lower())
    words = clean_term.split()

    if words:
        last_word = words[-1]
        if last_word.endswith("ies") and len(last_word) > 4:
            words[-1] = last_word[:-3] + "y"
        elif last_word.endswith("s") and not last_word.endswith(("ss", "us", "is")):
            words[-1] = last_word[:-1]

    return " ".join(words)
