""" "Delete my data" on the server (project document, "Identity and sign-in").

Deletes what the server holds for one app install: the device, the family contact, the checked
messages with their results, unfinished complaints, and the complainant's details on every
complaint.

A complaint that was already sent stays with the Authority Desk as a ticket, with the masked
message and the result it shows. The install's `users` row then stays as the owner of those
tickets. It holds no name, number or token, and with the device gone no phone can reach it.
"""

from __future__ import annotations

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.complaints.identity import delete_for_user
from app.family.contact import delete_contact
from app.models import Analysis, Case, Complaint, Device, Message, User


async def erase_user(session: AsyncSession, user_id: int) -> int:
    """Delete this app user's data. Returns how many sent complaints stay as tickets.

    The caller commits.
    """
    await delete_for_user(session, user_id)  # name, NIC, phone, district; the ticket says why
    await delete_contact(session, user_id)
    await session.execute(delete(Device).where(Device.user_id == user_id))

    tickets = int(
        await session.scalar(select(func.count()).select_from(Case).where(Case.user_id == user_id))
        or 0
    )
    if tickets == 0:
        # Nothing was sent: the database removes the user's other rows with the user.
        await session.execute(delete(User).where(User.id == user_id))
        return 0

    sent = select(Case.complaint_id).where(Case.user_id == user_id, Case.complaint_id.is_not(None))
    await session.execute(
        delete(Complaint).where(Complaint.user_id == user_id, Complaint.id.not_in(sent))
    )
    # Only sent complaints are left; keep their messages and the results the tickets point to.
    of_complaints = select(Complaint.message_id).where(Complaint.user_id == user_id)
    of_tickets = (
        select(Analysis.message_id)
        .join(Case, Case.analysis_id == Analysis.id)
        .where(Case.user_id == user_id)
    )
    await session.execute(
        delete(Message).where(
            Message.user_id == user_id,
            Message.id.not_in(of_complaints),
            Message.id.not_in(of_tickets),
        )
    )
    await session.execute(
        update(User).where(User.id == user_id).values(preferred_lang=None, consent_report_at=None)
    )
    return tickets
