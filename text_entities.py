"""Tiny helper to build Telegram text with entities (mentions, code) without parse_mode.

Telegram counts entity offsets in UTF-16 code units, so emojis need care.
Using entities means names with * _ < > never break formatting.
"""
from __future__ import annotations

from telegram import MessageEntity, User


def _u16(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


class EntityText:
    def __init__(self) -> None:
        self.text = ""
        self.entities: list[MessageEntity] = []

    def add(self, text: str, kind: str | None = None, user: User | None = None) -> "EntityText":
        text = str(text)
        if kind and text:
            self.entities.append(MessageEntity(
                type=kind, offset=_u16(self.text), length=_u16(text), user=user))
        self.text += text
        return self

    def mention(self, user: User) -> "EntityText":
        name = (user.full_name or user.first_name or "User").strip() or "User"
        return self.add(name, "text_mention", user=user)

    def code(self, text) -> "EntityText":
        return self.add(str(text), "code")

    def bold(self, text) -> "EntityText":
        return self.add(str(text), "bold")
