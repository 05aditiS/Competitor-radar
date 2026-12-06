import re
from typing import Any

_AMOUNT = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_CURRENCY = r"(?:USD|EUR|GBP|INR|[$€£₹])"
_PRICE_PATTERN = re.compile(
    rf"(?<![\w])(?:"
    rf"(?P<currency_before>{_CURRENCY})\s*(?P<amount_before>{_AMOUNT})(?![\d,.])"
    rf"|(?P<amount_after>{_AMOUNT})\s*(?P<currency_after>USD|EUR|GBP|INR)\b"
    rf")",
    re.IGNORECASE,
)
_PERIOD_SUFFIX = re.compile(
    r"(?:\s*(?:/\s*(?:mo|month|yr|year)|per\s+(?:month|year)|"
    r"(?:per\s+)?(?:month|year)ly))+\s*[.,;:!?]*\s*$",
    re.IGNORECASE,
)
_CURRENCY_CODES = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "₹": "INR",
}


def _label_without_prices(line: str) -> str:
    label = _PRICE_PATTERN.sub("", line)
    label = _PERIOD_SUFFIX.sub("", label)
    label = re.sub(r"[\s:：|–—-]+$", "", label).strip()
    return label[:60].rstrip()


def extract_fields(text: str) -> dict[str, dict[str, dict[str, Any]]]:
    lines = text.splitlines()
    prices: dict[str, dict[str, Any]] = {}
    for index, line in enumerate(lines):
        matches = list(_PRICE_PATTERN.finditer(line))
        if not matches:
            continue
        label = _label_without_prices(line)
        if not label:
            for previous_line in reversed(lines[:index]):
                label = _label_without_prices(previous_line)
                if label:
                    break
        if not label:
            label = "Price"

        for match in matches:
            currency = match.group("currency_before") or match.group("currency_after")
            amount = match.group("amount_before") or match.group("amount_after")
            if currency is None or amount is None:
                continue
            currency = currency.upper() if currency.isalpha() else _CURRENCY_CODES[currency]
            unique_label = label
            suffix = 2
            while unique_label in prices:
                unique_label = f"{label} ({suffix})"
                suffix += 1
            prices[unique_label] = {
                "amount": float(amount.replace(",", "")),
                "currency": currency,
                "raw": match.group(0).strip(),
            }
    return {"prices": prices}


def diff_fields(
    old: dict[str, Any] | None,
    new: dict[str, Any] | None,
) -> dict[str, dict[str, list[dict[str, Any]]]] | None:
    old_prices = (old or {}).get("prices", {})
    new_prices = (new or {}).get("prices", {})
    changed: list[dict[str, Any]] = []
    added: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []

    for label, new_price in new_prices.items():
        old_price = old_prices.get(label)
        if old_price is None:
            added.append({"label": label, **new_price})
            continue
        if old_price["amount"] == new_price["amount"] and old_price["currency"] == new_price["currency"]:
            continue
        old_amount = old_price["amount"]
        pct_change = (
            round((new_price["amount"] - old_amount) / old_amount * 100, 1)
            if old_amount != 0
            else None
        )
        changed.append(
            {
                "label": label,
                "old": old_price,
                "new": new_price,
                "pct_change": pct_change,
            }
        )

    for label, old_price in old_prices.items():
        if label not in new_prices:
            removed.append({"label": label, **old_price})

    if not changed and not added and not removed:
        return None
    return {"prices": {"changed": changed, "added": added, "removed": removed}}


def format_diff(diff: dict[str, Any] | None) -> list[str]:
    if not diff:
        return []
    lines: list[str] = []
    prices = diff.get("prices", {})
    for item in prices.get("changed", []):
        old_raw = item["old"]["raw"]
        new_raw = item["new"]["raw"]
        pct_change = item["pct_change"]
        change = f" ({pct_change:+.1f}%)" if pct_change is not None else ""
        lines.append(f"{item['label']}: {old_raw} → {new_raw}{change}")
    for item in prices.get("added", []):
        lines.append(f"{item['label']}: added {item['raw']}")
    for item in prices.get("removed", []):
        lines.append(f"{item['label']}: removed {item['raw']}")
    return lines
