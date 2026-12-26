from datetime import date, datetime
from types import TracebackType
from typing import Any, Protocol
from uuid import UUID

from setlist_bot.domain.entities import Concert, Confirmation, Entity, GigInvitation, Group


class Store(Protocol):
    """RU: Порт доступа к данным, не связанный с SQLAlchemy.

    Store не проверяет членство автоматически. Прикладной сценарий обязан сначала
    проверить права и после пакетного чтения проверить group_id каждой записи.
    EN: Persistence interface independent of SQLAlchemy. This is not an authorization
    boundary: use cases must validate membership and every loaded entity's tenant.
    """

    async def get[T: Entity](self, kind: type[T], entity_id: UUID, *, lock: bool = False) -> T: ...

    async def get_many[T: Entity](self, kind: type[T], identifiers: set[UUID]) -> list[T]: ...

    async def find[T: Entity](self, kind: type[T], **filters: Any) -> list[T]: ...

    async def exists[T: Entity](self, kind: type[T], **filters: Any) -> bool: ...

    async def pdf_backgrounds(self, group_id: UUID) -> list[tuple[UUID, str]]: ...

    async def concert_cards(self, group_id: UUID, concert_id: UUID) -> list[Confirmation]: ...

    async def publication_delivery(
        self, identifier: UUID, group_id: UUID, concert_id: UUID, chat_id: int
    ) -> str: ...

    async def visible_concert_ids(self, user_id: UUID, group_id: UUID) -> set[UUID]: ...

    async def approved_concert_ids(self, concert_ids: set[UUID]) -> set[UUID]: ...

    async def accepted_replacement_sources(self, source_ids: set[UUID]) -> set[UUID]: ...

    async def roster_invitations(self, group_id: UUID, concert_id: UUID) -> list[GigInvitation]: ...

    async def personal_invitations(
        self,
        user_id: UUID,
        invitation_id: UUID | None = None,
        *,
        group_id: UUID | None = None,
        concert_ids: set[UUID] | None = None,
    ) -> list[GigInvitation]: ...

    async def concerts_for_user(
        self,
        user_id: UUID,
        current: date,
        *,
        offset: int,
        limit: int,
        past: bool = False,
        admin_only: bool = False,
        group_id: UUID | None = None,
    ) -> list[tuple[Concert, Group]]: ...

    async def expired[T: Entity](self, kind: type[T], field: str, before: datetime) -> list[T]: ...

    async def lock_chat(self, chat_id: int) -> None: ...

    async def reset_bot_user(self, identifier: UUID, telegram_id: int) -> str: ...

    async def lock_role_dictionary(self) -> None: ...

    async def lock_people(self, identifiers: set[UUID]) -> None: ...

    async def staffing_conflicts(
        self, identifiers: set[UUID], when: date, exclude: UUID | None
    ) -> dict[UUID, tuple[int, int]]: ...

    def add(self, entity: Entity) -> None: ...

    async def delete(self, entity: Entity) -> None: ...

    async def flush(self) -> None: ...


class UnitOfWork(Protocol):
    store: Store

    async def __aenter__(self) -> "UnitOfWork": ...

    async def __aexit__(
        self,
        typ: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
