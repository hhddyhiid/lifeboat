"""A base58 check for addresses, so a typo never becomes an upstream call."""
from __future__ import annotations

_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def is_base58_address(value: str) -> bool:
    if not value or not 32 <= len(value) <= 44:
        return False
    number = 0
    for char in value:
        if char not in _ALPHABET:
            return False
        number = number * 58 + _ALPHABET.index(char)
    leading = len(value) - len(value.lstrip("1"))
    body = len(number.to_bytes((number.bit_length() + 7) // 8, "big")) if number else 0
    return body + leading == 32
