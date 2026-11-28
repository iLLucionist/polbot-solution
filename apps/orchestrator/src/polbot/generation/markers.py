"""The tags that delimit the blocks of a message to the model, and their removal from a text.

A text put between two tags must not close its block and pose as another block or as
the instructions (design §5.4), so every tag of the message is removed from it.
"""

import re


def remove_markers(text: str, names: tuple[str, ...]) -> str:
    """Return the text without the opening and closing tags with these names.

    Case and spaces inside a tag do not matter: `</ FRAGMENTS >` is a tag too.
    """
    alternatives = "|".join(re.escape(name) for name in names)
    marker = re.compile(rf"</?\s*(?:{alternatives})\s*>", re.IGNORECASE)

    # Removing one tag can join the text around it into a new tag, so repeat until none is left.
    while marker.search(text):
        text = marker.sub("", text)
    return text
