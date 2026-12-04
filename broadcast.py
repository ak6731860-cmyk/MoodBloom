"""Send one message to many users safely (rate limits, blocked users)."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError

logger = logging.getLogger(__name__)

# Telegram allows roughly 30 messages per second; stay comfortably below.
DEFAULT_DELAY = 0.06


@dataclass
class BroadcastResult:
    sent: int = 0
    blocked: list[int] = field(default_factory=list)
    failed: list[int] = field(default_factory=list)


async def run_broadcast(
    user_ids: list[int],
    send_one: Callable[[int], Awaitable[object]],
    *,
    delay: float = DEFAULT_DELAY,
    on_progress: Callable[[int, int], Awaitable[None]] | None = None,
    progress_every: int = 50,
) -> BroadcastResult:
    result = BroadcastResult()
    total = len(user_ids)
    for position, user_id in enumerate(user_ids, start=1):
        try:
            try:
                await send_one(user_id)
            except RetryAfter as error:
                await asyncio.sleep(float(error.retry_after) + 1)
                await send_one(user_id)
            result.sent += 1
        except Forbidden:
            result.blocked.append(user_id)  # user blocked the bot / left
        except BadRequest as error:
            text = str(error).lower()
            if "chat not found" in text or "user is deactivated" in text:
                result.blocked.append(user_id)
            else:
                logger.warning("Broadcast to %s failed: %s", user_id, error)
                result.failed.append(user_id)
        except TelegramError as error:
            logger.warning("Broadcast to %s failed: %s", user_id, error)
            result.failed.append(user_id)
        if on_progress and position % progress_every == 0 and position < total:
            await on_progress(position, total)
        await asyncio.sleep(delay)
    return result
