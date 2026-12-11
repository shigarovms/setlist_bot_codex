"""Keep each administrator's Telegram review tied to a specific application version."""

from uuid import UUID

from setlist_bot.application.ports import Store
from setlist_bot.domain.entities import Group, Membership, Outbox, User


async def queue_review(
    store: Store, member: Membership, change: str = "review", actor: UUID | None = None
) -> None:
    group = await store.get(Group, member.group_id)
    admins = {
        m.user_id
        for m in await store.find(Membership, group_id=group.id, role="admin", status="active")
    }
    recipients = admins if change == "review" else {UUID(key) for key in member.review_messages}
    for person in await store.get_many(User, recipients & admins):
        store.add(
            Outbox(
                support_kind="join_dm",
                text=change,
                group_id=group.id,
                chat_id=person.telegram_id,
                payload={
                    "member": str(member.id),
                    "version": member.version,
                    "recipient": str(person.id),
                    "epoch": group.lifecycle_version,
                    "message": member.review_messages.get(str(person.id)),
                    "actor": str(actor) if actor else None,
                },
            )
        )
    if change != "review":
        member.review_messages = {}


async def applicant_result(store: Store, member: Membership, accepted: bool) -> None:
    group = await store.get(Group, member.group_id)
    person = await store.get(User, member.user_id)
    member.join_outcome = accepted
    store.add(
        Outbox(
            support_kind="join_dm",
            text="joined" if accepted else "declined",
            chat_id=person.telegram_id,
            group_id=group.id,
            payload={
                "member": str(member.id),
                "epoch": group.lifecycle_version,
                "version": member.version,
                "recipient": str(person.id),
            },
        )
    )
