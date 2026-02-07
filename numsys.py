"""Number system helpers for the workbook notebooks.

Everything is exact: values are held as Python ints or fractions.Fraction,
so 0.1 really means one tenth, not the nearest float.
"""
# shortcut: no IEEE 754 floating point formats (sign/exponent/mantissa), add them if a notebook covers floats.
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import NamedTuple

DIGITS = "0123456789ABCDEF"


class Converted(NamedTuple):
    text: str     # digits in the target base, e.g. "1010.101"
    exact: bool   # False when the fraction was cut off at max_frac_digits
    steps: list   # the worked steps, one line each


class Parsed(NamedTuple):
    value: object  # int when there is no fraction, otherwise Fraction
    steps: list


class Sum(NamedTuple):
    bits: str       # n-bit result pattern
    value: int      # what that pattern means as a signed number
    carry: int      # carry out of the leftmost bit (before any end-around add)
    overflow: bool  # True when the real sum does not fit in n bits
    steps: list


def _check_base(base):
    if not 2 <= base <= 16:
        raise ValueError("base must be between 2 and 16")


def _dec(q):
    """Show a Fraction as a decimal when it terminates, else as p/q."""
    q = Fraction(q)
    d = q.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    if d != 1:
        return f"{q.numerator}/{q.denominator}"
    with localcontext() as ctx:
        # Enough digits for the exact terminating decimal, however long.
        ctx.prec = len(str(q.numerator)) + q.denominator.bit_length() + 1
        return format(Decimal(q.numerator) / Decimal(q.denominator), "f")


def to_base(value, base, max_frac_digits=12):
    """Convert a decimal number (int, float, str or Fraction) to base 2-16.

    Integer part: divide by the base, the remainders read bottom-up are the digits.
    Fraction part: multiply by the base, the integer parts read top-down are the digits.
    """
    _check_base(base)
    # str() first so 0.1 means one tenth, not the float 0.1000000000000000055...
    v = Fraction(str(value)) if isinstance(value, float) else Fraction(value)
    sign = "-" if v < 0 else ""
    v = abs(v)
    whole, frac = divmod(v.numerator, v.denominator)
    frac = Fraction(frac, v.denominator)
    steps = []

    # Integer part by repeated division.
    digits = []
    n = whole
    if n == 0:
        digits.append("0")
        steps.append("integer part is 0")
    while n > 0:
        q, r = divmod(n, base)
        steps.append(f"{n} / {base} = {q} remainder {r} -> digit {DIGITS[r]}")
        digits.append(DIGITS[r])
        n = q
    int_text = "".join(reversed(digits))
    if whole > 0:
        steps.append(f"read the remainders bottom to top: {int_text}")

    # Fraction part by repeated multiplication.
    # shortcut: a repeating fraction is cut at max_frac_digits, not written as 0.0(0011); add that if readers ask.
    frac_digits = []
    seen = set()
    while frac and len(frac_digits) < max_frac_digits:
        if seen is not None and frac in seen:
            steps.append(f"fraction {_dec(frac)} came up before, so the digits repeat forever")
            seen = None  # only report the repeat once
        elif seen is not None:
            seen.add(frac)
        product = frac * base
        d = product.numerator // product.denominator
        steps.append(f"{_dec(frac)} x {base} = {_dec(product)} -> digit {DIGITS[d]}")
        frac_digits.append(DIGITS[d])
        frac = product - d
    exact = frac == 0
    if frac_digits:
        steps.append(f"read the digits top to bottom: .{''.join(frac_digits)}")
    if not exact:
        steps.append(f"stopped after {max_frac_digits} fraction digits; the result is truncated")

    text = sign + int_text + ("." + "".join(frac_digits) if frac_digits else "")
    steps.append(f"result: {text}" + ("" if exact else " (not exact)"))
    return Converted(text, exact, steps)


def from_base(text, base):
    """Convert a digit string like "1A.8" in base 2-16 to its exact decimal value.

    Each digit is multiplied by the base raised to its position (..., 1, 0, -1, -2, ...).
    """
    _check_base(base)
    text = text.strip().upper()
    sign = -1 if text.startswith("-") else 1
    body = text[1:] if text[:1] in "+-" else text
    int_part, _, frac_part = body.partition(".")
    if not (int_part or frac_part):
        raise ValueError("no digits")
    total = Fraction(0)
    steps = []
    for power, ch in zip(range(len(int_part) - 1, -len(frac_part) - 1, -1), int_part + frac_part):
        d = DIGITS.find(ch)
        if not 0 <= d < base:
            raise ValueError(f"{ch!r} is not a digit in base {base}")
        term = d * Fraction(base) ** power
        steps.append(f"{ch} x {base}^{power} = {_dec(term)}")
        total += term
    total *= sign
    value = total.numerator if total.denominator == 1 else total
    steps.append(f"sum: {_dec(total)}")
    return Parsed(value, steps)


def _pattern(value, bits):
    return format(value % (1 << bits), f"0{bits}b")


def ones_complement(value, bits):
    """n-bit 1's complement pattern of a signed int: negatives flip every bit."""
    limit = (1 << (bits - 1)) - 1
    if not -limit <= value <= limit:
        raise ValueError(f"{value} does not fit in {bits}-bit 1's complement")
    p = _pattern(abs(value), bits)
    return p.translate(str.maketrans("01", "10")) if value < 0 else p


def twos_complement(value, bits):
    """n-bit 2's complement pattern of a signed int: flip every bit, then add 1."""
    if not -(1 << (bits - 1)) <= value < (1 << (bits - 1)):
        raise ValueError(f"{value} does not fit in {bits}-bit 2's complement")
    return _pattern(value, bits)


def ones_value(pattern):
    """Signed value of a 1's complement pattern. 111...1 is negative zero, i.e. 0."""
    n = int(pattern, 2)
    return n - (1 << len(pattern)) + 1 if pattern[0] == "1" else n


def twos_value(pattern):
    """Signed value of a 2's complement pattern: the top bit weighs -2^(n-1)."""
    n = int(pattern, 2)
    return n - (1 << len(pattern)) if pattern[0] == "1" else n


def _digits(number, base, width):
    """Digit string of `number` (int magnitude or digit string) padded to width."""
    _check_base(base)
    if isinstance(number, int):
        number = to_base(number, base).text
    if not number:
        raise ValueError("no digits")
    number = number.upper().zfill(width)
    if len(number) > width or any(DIGITS.find(c) not in range(base) for c in number):
        raise ValueError(f"{number!r} is not a {width}-digit base-{base} number")
    return number


def diminished_radix_complement(number, base, width):
    """(r-1)'s complement: subtract every digit from base-1. Same as r^n - 1 - N."""
    s = _digits(number, base, width)
    return "".join(DIGITS[base - 1 - DIGITS.index(c)] for c in s)


def radix_complement(number, base, width):
    """r's complement: r^n - N, kept to `width` digits (so the complement of 0 is 0)."""
    s = _digits(number, base, width)
    n = (base ** width - int(s, base)) % base ** width
    return to_base(n, base).text.zfill(width)


def _add(a, b, bits, encode, decode, end_around):
    pa, pb = encode(a, bits), encode(b, bits)
    raw = int(pa, 2) + int(pb, 2)
    carry = raw >> bits
    result = raw % (1 << bits)
    steps = [f"  {pa}  ({a})", f"+ {pb}  ({b})", f"= {carry} {_pattern(result, bits)}  (carry {carry})"]
    if end_around and carry:
        result += 1  # cannot carry again: result was at most 2^n - 2 here
        steps.append(f"end-around carry: add the 1 back in -> {_pattern(result, bits)}")
    out = _pattern(result, bits)
    # Overflow: both inputs have the same sign but the result has the other sign.
    overflow = pa[0] == pb[0] and out[0] != pa[0]
    value = decode(out)
    if end_around and out == "1" * bits:
        steps.append("all ones is negative zero in 1's complement; it means 0")
    steps.append(f"result {out} = {value}" + (f"  OVERFLOW: {a} + {b} = {a + b} does not fit" if overflow else ""))
    return Sum(out, value, carry, overflow, steps)


def add_ones(a, b, bits):
    """Add two signed ints in n-bit 1's complement, with end-around carry."""
    return _add(a, b, bits, ones_complement, ones_value, end_around=True)


def add_twos(a, b, bits):
    """Add two signed ints in n-bit 2's complement; the carry out is dropped."""
    return _add(a, b, bits, twos_complement, twos_value, end_around=False)
