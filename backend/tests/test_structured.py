import pytest

from app.services.structured import diff_fields, extract_fields, format_diff


@pytest.mark.parametrize(
    ("text", "label", "amount", "currency"),
    [
        ("Pro plan: $99/mo", "Pro plan", 99.0, "USD"),
        ("Team: €1,299.00 per month", "Team", 1299.0, "EUR"),
        ("GBP 19.50", "Price", 19.5, "GBP"),
        ("Enterprise £2,000", "Enterprise", 2000.0, "GBP"),
        ("₹499 per month", "Price", 499.0, "INR"),
        ("Business: 1,299.00 INR", "Business", 1299.0, "INR"),
    ],
)
def test_extracts_supported_price_formats(
    text: str,
    label: str,
    amount: float,
    currency: str,
) -> None:
    price = next(iter(extract_fields(text)["prices"].values()))
    assert price["amount"] == amount
    assert price["currency"] == currency
    assert next(iter(extract_fields(text)["prices"])) == label


def test_uses_previous_nonempty_line_and_makes_repeated_labels_unique() -> None:
    fields = extract_fields("Pro plan\n$99/mo\nPro plan\n$79/mo")

    assert list(fields["prices"]) == ["Pro plan", "Pro plan (2)"]


def test_price_diff_reports_changed_added_removed_and_formats_lines() -> None:
    old = extract_fields("Pro: $99/mo\nLegacy: £20")
    new = extract_fields("Pro: $79/mo\nBusiness: €49")

    diff = diff_fields(old, new)

    assert diff is not None
    assert diff["prices"]["changed"][0]["pct_change"] == -20.2
    assert diff["prices"]["added"][0]["label"] == "Business"
    assert diff["prices"]["removed"][0]["label"] == "Legacy"
    assert format_diff(diff) == [
        "Pro: $99 → $79 (-20.2%)",
        "Business: added €49",
        "Legacy: removed £20",
    ]


def test_identical_structured_fields_have_no_diff() -> None:
    fields = extract_fields("Starter: USD 19 per month")

    assert diff_fields(fields, fields) is None
