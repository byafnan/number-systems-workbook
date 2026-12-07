# number-systems-workbook

[![tests](https://github.com/byafnan/number-systems-workbook/actions/workflows/tests.yml/badge.svg)](https://github.com/byafnan/number-systems-workbook/actions/workflows/tests.yml)

A self-study workbook on number systems: converting between bases, complements, and signed binary addition with overflow. Three Jupyter notebooks explain each topic, walk through examples, and end with exercises whose answers are hidden until you open them. A small Python module, `numsys.py`, does the arithmetic and prints every step, so you can check your own working.

**Open it:** https://colab.research.google.com/github/byafnan/number-systems-workbook/blob/main/01_base_conversion.ipynb (runs in your browser on Google Colab, no install)

## Notebooks

| Notebook | Topic | Open |
| --- | --- | --- |
| `01_base_conversion.ipynb` | Bases 2 to 16, integer and fraction parts, repeating fractions, binary/octal/hex grouping | [Colab](https://colab.research.google.com/github/byafnan/number-systems-workbook/blob/main/01_base_conversion.ipynb) |
| `02_complements.ipynb` | 1's and 2's complement, r's and (r-1)'s complement in any base, subtraction by adding | [Colab](https://colab.research.google.com/github/byafnan/number-systems-workbook/blob/main/02_complements.ipynb) |
| `03_signed_addition_and_overflow.ipynb` | Adding in 1's complement (end-around carry) and 2's complement, carry vs overflow | [Colab](https://colab.research.google.com/github/byafnan/number-systems-workbook/blob/main/03_signed_addition_and_overflow.ipynb) |

The notebooks are saved with their outputs, so you can read them on GitHub without running anything. In Colab, the first cell downloads `numsys.py` next to the notebook.

## Run locally

Python 3.10 or newer, no packages needed for `numsys.py` itself.

```
git clone https://github.com/byafnan/number-systems-workbook
cd number-systems-workbook
jupyter notebook          # or open the .ipynb files in VS Code
```

## Quick API examples

```python
>>> from numsys import *
>>> r = to_base(45.625, 2)
>>> r.text, r.exact
('101101.101', True)
>>> print("\n".join(r.steps))
45 / 2 = 22 remainder 1 -> digit 1
22 / 2 = 11 remainder 0 -> digit 0
11 / 2 = 5 remainder 1 -> digit 1
5 / 2 = 2 remainder 1 -> digit 1
2 / 2 = 1 remainder 0 -> digit 0
1 / 2 = 0 remainder 1 -> digit 1
read the remainders bottom to top: 101101
0.625 x 2 = 1.25 -> digit 1
0.25 x 2 = 0.5 -> digit 0
0.5 x 2 = 1 -> digit 1
read the digits top to bottom: .101
result: 101101.101
>>> to_base(0.1, 2)[:2]                  # repeats forever, cut at 12 digits
('0.000110011001', False)
>>> float(from_base("2D.A", 16).value)
45.625
>>> twos_complement(-58, 8), ones_complement(-58, 8)
('11000110', '11000101')
>>> radix_complement(90, 16, 4), diminished_radix_complement(90, 16, 4)
('FFA6', 'FFA5')
>>> s = add_twos(100, 50, 8)
>>> s.bits, s.value, s.carry, s.overflow
('10010110', -106, 0, True)
>>> print("\n".join(add_ones(-9, -14, 8).steps))
  11110110  (-9)
+ 11110001  (-14)
= 1 11100111  (carry 1)
end-around carry: add the 1 back in -> 11101000
result 11101000 = -23
```

| Function | Returns |
| --- | --- |
| `to_base(value, base, max_frac_digits=12)` | `text`, `exact`, `steps` |
| `from_base(text, base)` | `value` (int, or `Fraction` if there is a fraction part), `steps` |
| `ones_complement(value, bits)`, `twos_complement(value, bits)` | bit pattern string |
| `ones_value(pattern)`, `twos_value(pattern)` | signed int |
| `radix_complement(number, base, width)`, `diminished_radix_complement(...)` | digit string; `number` is an int or a digit string in that base |
| `add_ones(a, b, bits)`, `add_twos(a, b, bits)` | `bits`, `value`, `carry`, `overflow`, `steps` |

## How it works

All values are held as Python ints or `fractions.Fraction`, so nothing is rounded. A float like `0.1` is read through `str()` first, so it means one tenth. Integer parts are converted by repeated division, fraction parts by repeated multiplication, and the loop stops after `max_frac_digits` digits if the fraction never reaches zero. Addition adds the two n-bit patterns as unsigned numbers, then either drops the carry (2's complement) or adds it back in (1's complement). Overflow is flagged when both inputs have the same sign and the result has the other sign.

## Tests

```
pip install pytest nbformat
pytest -q
```

The tests compare `to_base` and `from_base` with Python's `format()` and `int(x, base)` for every value 0 to 4095 in bases 2, 8 and 16, check exact and repeating fractions, round-trip values in every base, check every pair of 8-bit numbers in 2's and 1's complement addition against Python integer arithmetic (value and overflow), and run every code cell of each notebook.

## Limitations

- No IEEE 754 floating point (sign, exponent, mantissa). Fractions here are fixed-point only.
- A repeating fraction is cut off and flagged with `exact=False`; it is not written with its repeating block marked.
- Bases 2 to 16 only.

## License

© Afnan Amirruddin. All rights reserved. Shared for viewing and learning.
