from app.services.idempotency import build_idempotency_key


def test_idempotency_key_uses_normalized_input_and_time_window():
    first = build_idempotency_key(" Paid   500 Diesel ", 100, 60)
    second = build_idempotency_key("paid 500 diesel", 119, 60)
    third = build_idempotency_key("paid 500 diesel", 181, 60)

    assert first == second
    assert first != third
