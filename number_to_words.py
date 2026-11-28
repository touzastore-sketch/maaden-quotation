"""English number-to-words formatter tailored for Qatari Riyals (Q.R.)."""

from decimal import Decimal, ROUND_HALF_UP

_ONES = [
    "",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]

_TENS = [
    "",
    "",
    "twenty",
    "thirty",
    "forty",
    "fifty",
    "sixty",
    "seventy",
    "eighty",
    "ninety",
]

_SCALES = [
    (1_000_000_000_000, "trillion"),
    (1_000_000_000, "billion"),
    (1_000_000, "million"),
    (1_000, "thousand"),
]


def _under_thousand(n: int) -> str:
    if n == 0:
        return ""
    parts = []
    hundreds, rem = divmod(n, 100)
    if hundreds:
        parts.append(f"{_ONES[hundreds]} hundred")
    if rem:
        if rem < 20:
            parts.append(_ONES[rem])
        else:
            tens, ones = divmod(rem, 10)
            parts.append(f"{_TENS[tens]}-{_ONES[ones]}" if ones else _TENS[tens])
    return " ".join(parts)


def int_to_words(n: int) -> str:
    """Convert a non-negative integer into English words (lowercase)."""
    if n == 0:
        return "zero"
    if n < 0:
        return f"minus {int_to_words(-n)}"

    chunks = []
    remainder = n
    for value, label in _SCALES:
        count, remainder = divmod(remainder, value)
        if count:
            chunks.append(f"{_under_thousand(count)} {label}")
    if remainder:
        chunks.append(_under_thousand(remainder))
    return ", ".join(chunks)


def amount_to_qr_words(amount, currency_label: str = "Q.R.", subunit_label: str = "Dirhams") -> str:
    """Format a monetary amount into capitalized English words for Q.R.

    Example:
        1800 -> "One thousand, eight hundred Q.R."
        1850.50 -> "One thousand, eight hundred fifty Q.R. and fifty Dirhams"
    """
    dec = Decimal(str(amount or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if dec < 0:
        dec = abs(dec)

    whole = int(dec)
    cents = int((dec - Decimal(whole)) * 100)

    whole_words = int_to_words(whole)
    whole_words = whole_words[0].upper() + whole_words[1:]

    if cents == 0:
        return f"{whole_words} {currency_label}"

    cents_words = int_to_words(cents)
    unit = "Dirham" if cents == 1 else subunit_label
    return f"{whole_words} {currency_label} and {cents_words} {unit}"
