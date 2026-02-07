import contextlib
import io
import os
import sys
from fractions import Fraction
from pathlib import Path

import nbformat
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from numsys import (add_ones, add_twos, diminished_radix_complement, from_base,  # noqa: E402
                    ones_complement, ones_value, radix_complement, to_base,
                    twos_complement, twos_value)

FORMATS = {2: "b", 8: "o", 16: "X"}


@pytest.mark.parametrize("base", [2, 8, 16])
def test_integers_match_python(base):
    for v in range(4096):
        text = format(v, FORMATS[base])
        assert to_base(v, base).text == text
        assert int(to_base(v, base).text, base) == v
        assert from_base(text, base).value == int(text, base) == v


def test_exact_binary_fraction():
    r = to_base(0.625, 2)  # 0.625 = 1/2 + 1/8
    assert (r.text, r.exact) == ("0.101", True)
    assert to_base(45.625, 2).text == "101101.101"
    assert from_base("0.101", 2).value == Fraction(5, 8)


def test_repeating_fraction_is_flagged():
    r = to_base(0.1, 2)
    assert not r.exact
    assert r.text == "0.000110011001"  # 0.1 = 0.0(0011) repeating, cut at 12 digits
    assert any("repeat" in s for s in r.steps)
    assert to_base(Fraction(1, 3), 3).exact  # 1/3 is 0.1 exactly in base 3


def test_truncated_but_not_repeating():
    r = to_base(Fraction(1, 2 ** 20), 2, max_frac_digits=8)
    assert (r.text, r.exact) == ("0.00000000", False)


def test_other_bases_and_negatives():
    assert to_base(200, 7).text == "404"        # 4*49 + 0*7 + 4 = 200
    assert to_base(-26.75, 16).text == "-1A.C"
    assert from_base("-1a.c", 16).value == Fraction(-107, 4)
    assert from_base("0.3", 12).value == Fraction(1, 4)


def test_bad_input():
    with pytest.raises(ValueError):
        from_base("129", 8)
    with pytest.raises(ValueError):
        to_base(5, 17)


@pytest.mark.parametrize("base", range(2, 17))
def test_round_trip(base):
    for v in [Fraction(n, base ** k) for n in range(0, 300, 7) for k in (0, 1, 3)]:
        r = to_base(v, base)
        assert r.exact
        assert from_base(r.text, base).value == v
    for text in ["10", "1.1", "0.01"]:
        assert to_base(from_base(text, base).value, base).text == text


def test_complement_patterns():
    assert ones_complement(-37, 8) == "11011010"  # 37 = 00100101, flip every bit
    assert twos_complement(-37, 8) == "11011011"  # ... then add 1
    assert twos_complement(37, 8) == "00100101"
    assert ones_complement(-127, 8) == "10000000"
    assert twos_complement(-128, 8) == "10000000"
    for bad in (lambda: ones_complement(-128, 8), lambda: twos_complement(128, 8)):
        with pytest.raises(ValueError):
            bad()
    for v in range(-127, 128):
        assert ones_value(ones_complement(v, 8)) == v
        assert twos_value(twos_complement(v, 8)) == v


def wrap8(x):
    return (x + 128) % 256 - 128


def test_every_8_bit_pair_twos():
    for a in range(-128, 128):
        for b in range(-128, 128):
            r = add_twos(a, b, 8)
            assert r.value == wrap8(a + b)
            assert r.overflow == (not -128 <= a + b <= 127)
            assert r.carry == (((a & 255) + (b & 255)) >> 8)
            assert r.bits == format((a + b) & 255, "08b")


def test_every_8_bit_pair_ones():
    for a in range(-127, 128):
        for b in range(-127, 128):
            r = add_ones(a, b, 8)
            fits = -127 <= a + b <= 127
            assert r.overflow == (not fits)
            if fits:
                assert r.value == a + b


def test_end_around_carry():
    # -9 + -14 in 8 bits:  11110110 + 11110001 = 1 11100111,
    # wrap the carry back:  11100111 + 1 = 11101000 = -(00010111) = -23
    r = add_ones(-9, -14, 8)
    assert (r.carry, r.bits, r.value, r.overflow) == (1, "11101000", -23, False)
    r = add_ones(30, -12, 8)  # 00011110 + 11110011 = 1 00010001 -> 00010010 = 18
    assert (r.carry, r.bits, r.value) == (1, "00010010", 18)


def test_negative_zero():
    r = add_ones(5, -5, 8)
    assert (r.bits, r.value, r.carry) == ("11111111", 0, 0)
    assert ones_value("1111") == 0
    assert any("negative zero" in s for s in r.steps)


def test_overflow_examples():
    r = add_twos(100, 50, 8)
    assert (r.bits, r.value, r.overflow) == ("10010110", -106, True)
    r = add_twos(-100, -50, 8)
    assert (r.bits, r.value, r.carry, r.overflow) == ("01101010", 106, 1, True)
    r = add_twos(-1, -1, 8)  # carry out but no overflow
    assert (r.value, r.carry, r.overflow) == (-2, 1, False)


def test_radix_complements():
    # Hand check, 4 hex digits, N = 90 = 0x005A:
    #   15's: F-0 F-0 F-5 F-A  -> FFA5
    #   16's: FFA5 + 1         -> FFA6   (check: 16^4 - 90 = 65446 = 0xFFA6)
    assert diminished_radix_complement(90, 16, 4) == "FFA5"
    assert radix_complement(90, 16, 4) == "FFA6"
    # 5 octal digits, N = 90 = 00132: 7's = 77645, 8's = 77646 (8^5 - 90 = 32678)
    assert diminished_radix_complement(90, 8, 5) == "77645"
    assert radix_complement("132", 8, 5) == "77646"
    # base 10: 9's of 0250 is 9749, 10's is 9750
    assert diminished_radix_complement(250, 10, 4) == "9749"
    assert radix_complement(250, 10, 4) == "9750"
    assert radix_complement(0, 2, 6) == "000000"
    with pytest.raises(ValueError):
        radix_complement("12345", 8, 4)
    for base in range(2, 17):
        for n in range(0, base ** 3, 5):
            assert int(radix_complement(n, base, 3), base) == (base ** 3 - n) % base ** 3
            assert int(diminished_radix_complement(n, base, 3), base) == base ** 3 - 1 - n


@pytest.mark.parametrize("nb", sorted(ROOT.glob("*.ipynb")), ids=lambda p: p.name)
def test_notebook_runs(nb, monkeypatch):
    # Run every code cell in one shared namespace, like a kernel would.
    monkeypatch.chdir(ROOT)  # so the notebooks find numsys.py and skip the download
    ns = {}
    for cell in nbformat.read(nb, as_version=4).cells:
        if cell.cell_type == "code":
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                exec(compile(cell.source, f"{nb.name}", "exec"), ns)
            # The saved outputs on GitHub must match what the code prints today.
            saved = "".join(o.get("text", "") for o in cell.outputs if o.output_type == "stream")
            assert out.getvalue() == saved, f"stale output in {nb.name}: {cell.source[:40]!r}"


def test_three_notebooks_exist():
    assert len(list(ROOT.glob("*.ipynb"))) == 3


def test_sign_and_empty_inputs_rejected():
    with pytest.raises(ValueError):
        from_base("--1", 2)
    with pytest.raises(ValueError):
        radix_complement("", 8, 4)


def test_long_fraction_step_text_is_exact():
    # 45 hex digits after the point end at 2^-180: about 180 decimal places. The
    # printed sum must be the exact terminating decimal, not a 100-digit rounding.
    parsed = from_base("0." + "1" * 45, 16)
    printed = parsed.steps[-1].removeprefix("sum: ")
    assert Fraction(printed) == parsed.value
