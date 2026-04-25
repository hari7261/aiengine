from app.schemas.messages import ParsedTransaction


def confirmation_message(parsed: ParsedTransaction) -> str:
    amount = f"{parsed.amount:g}"
    category = parsed.category or "general"
    return f"Rs.{amount} {category} {parsed.type} recorded."


def clarification_message(reason: str | None) -> str:
    if reason == "low confidence":
        return "I couldn't fully understand. Is this an expense, sale, or purchase?"
    if reason == "amount must be greater than zero":
        return "Please send the amount again. I could not find a valid amount."
    return "I couldn't record this yet. Please clarify the transaction type and amount."


def duplicate_message() -> str:
    return "This transaction looks already recorded, so I skipped the duplicate."
