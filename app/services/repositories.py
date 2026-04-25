from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Business, Message, Transaction, User
from app.models.transaction import TransactionType
from app.schemas.messages import ParsedTransaction


async def get_or_create_user(session: AsyncSession, phone_number: str) -> User:
    result = await session.execute(select(User).where(User.phone_number == phone_number))
    user = result.scalar_one_or_none()
    if user:
        return user
    user = User(phone_number=phone_number)
    session.add(user)
    await session.flush()
    return user


async def get_or_create_business(session: AsyncSession, user: User, name: str) -> Business:
    result = await session.execute(
        select(Business).where(Business.user_id == user.id, Business.name == name)
    )
    business = result.scalar_one_or_none()
    if business:
        return business
    business = Business(user_id=user.id, name=name)
    session.add(business)
    await session.flush()
    return business


async def create_message(
    session: AsyncSession,
    user_id: UUID,
    raw_input: str,
    status: str,
    parsed_output: dict | None = None,
) -> Message:
    message = Message(
        user_id=user_id,
        raw_input=raw_input,
        parsed_output=parsed_output,
        status=status,
    )
    session.add(message)
    await session.flush()
    return message


async def create_transaction(
    session: AsyncSession,
    business_id: UUID,
    parsed: ParsedTransaction,
) -> Transaction:
    transaction = Transaction(
        business_id=business_id,
        type=TransactionType(parsed.type),
        amount=parsed.amount,
        category=parsed.category,
        description=parsed.description,
        gst_amount=parsed.gst_amount,
    )
    session.add(transaction)
    await session.flush()
    return transaction


async def list_transactions(session: AsyncSession, business_id: UUID) -> list[Transaction]:
    result = await session.execute(
        select(Transaction).where(Transaction.business_id == business_id).order_by(Transaction.created_at.desc())
    )
    return list(result.scalars().all())


async def summarize_transactions(session: AsyncSession, business_id: UUID) -> dict[str, float]:
    result = await session.execute(
        select(Transaction.type, func.coalesce(func.sum(Transaction.amount), 0))
        .where(Transaction.business_id == business_id)
        .group_by(Transaction.type)
    )
    totals = {"sale": 0.0, "expense": 0.0, "purchase": 0.0}
    for tx_type, total in result.all():
        totals[str(tx_type.value)] = float(total)
    return totals
