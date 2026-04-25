import pytest

from app.services.llm import deterministic_parse
from app.services.validation import validate_transaction


@pytest.mark.parametrize(
    ("text", "tx_type", "amount"),
    [
        ("paid 500 diesel", "expense", 500),
        ("received 2000 from Ravi", "sale", 2000),
        ("bought goods 10k", "purchase", 10000),
        ("kal ka diesel 2300", "expense", 2300),
    ],
)
def test_deterministic_parser_common_messages(text, tx_type, amount):
    parsed = deterministic_parse(text)
    assert parsed is not None
    assert parsed.type == tx_type
    assert parsed.amount == amount
    assert validate_transaction(parsed).ok


def test_messy_message_gets_low_confidence_clarification_path():
    parsed = deterministic_parse("5k diya")
    assert parsed is not None
    assert parsed.amount == 5000
    assert parsed.type == "expense"
    assert validate_transaction(parsed).ok


def test_validation_rejects_low_confidence():
    parsed = deterministic_parse("500")
    assert parsed is not None
    result = validate_transaction(parsed)
    assert not result.ok
    assert result.reason == "low confidence"
