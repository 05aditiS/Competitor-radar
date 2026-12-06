from app.services.classifier import changed_text


def test_changed_text_returns_only_new_sentences_and_lines() -> None:
    old = "The current platform is stable.\nCustomers can create reports."
    new = (
        "The current platform is stable.\n"
        "Customers can create reports. We launched an analytics feature."
    )

    assert changed_text(old, new) == "We launched an analytics feature."
