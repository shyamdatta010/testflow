"""Resolve one bounded, ordered set of attempts before persisting a run."""

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.executors.web_executor import browser_catalog
from app.models.testing import TestCase
from app.schemas.run import BrowserProfile

Attempt = tuple[uuid.UUID, BrowserProfile | None]


async def suite_attempts(
    session: AsyncSession, case_ids: list[uuid.UUID], profiles: list[BrowserProfile]
) -> list[Attempt]:
    web_ids = set(
        (
            await session.scalars(
                select(TestCase.id).where(TestCase.id.in_(case_ids), TestCase.type == "web")
            )
        ).all()
    )
    return [(cid, p) for cid in case_ids for p in (profiles if cid in web_ids else [None])]


async def check_attempts(attempts: list[Attempt]) -> None:
    if len(attempts) > 50:
        raise HTTPException(
            422,
            "Maximum 50 attempts per run after browser expansion. Select fewer cases or engines.",
        )
    requested = {p.browser for _, p in attempts if p}
    if requested:
        missing = [
            item["note"]
            for item in await browser_catalog()
            if item["id"] in requested and not item["available"]
        ]
        if missing:
            raise HTTPException(503, " ".join(missing))
