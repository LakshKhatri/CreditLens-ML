"""Pinned household PPP metadata and the sole API-to-model income conversion."""
import json
import math
from numbers import Real
from pathlib import Path

HOUSEHOLD_PPP = json.loads((Path(__file__).resolve().parent / 'data' / 'india_household_ppp.json').read_text(encoding='utf-8'))
if not math.isfinite(HOUSEHOLD_PPP['value']) or HOUSEHOLD_PPP['value'] <= 0:
    raise ValueError('The saved household PPP factor must be finite and positive.')


def model_units(values, income_mode='usd'):
    """Raw annual USD or INR lakh -> annual equivalent -> $10,000 units, once.

    Missing/invalid raw types still reach the existing model validator unchanged.
    PPP converts purchasing power, not market FX or historical inflation.
    """
    if income_mode not in ('usd', 'inr_lakh'):
        raise ValueError('income_mode must be usd or inr_lakh.')
    result = values.copy()
    income = result.get('income')
    if isinstance(income, Real) and not isinstance(income, bool):
        equivalent = income * 100000.0 / HOUSEHOLD_PPP['value'] if income_mode == 'inr_lakh' else income
        result['income'] = equivalent / 10000.0
    return result
