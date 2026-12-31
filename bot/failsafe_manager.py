import discord

from datetime import datetime, timedelta, timezone

from bot.signup.storage import get_storage_channel

from bot.discord_utils import get_text_channel

from bot.warning_manager import (
    get_warning_destination,
    has_signed_up,
    get_signup_post_url,
    get_or_create_warning_message,
    create_warning_content,
)

from bot.config import (
    WARNING_INTERVAL_HOURS,
    WARNING_ROUTING,
    ROLE_IDS,
    FAILSAFE_GRACE_MINUTES,
    FAILSAFE_1_WINDOW_HOURS,
    FAILSAFE_1_WARNING_BUFFER_MINUTES,
    FAILSAFE_2_WINDOW_HOURS,
    FAILSAFE_2_WARNING_BUFFER_MINUTES,
)


async def register_failsafe_withdrawal(bot, event_id: str):
    channel = await get_storage_channel(bot)

    if channel is None:
        return

    message, sent, _ = await get_or_create_warning_message(
        channel,
        event_id,
    )

    if message is None:
        return

    timestamp = int(discord.utils.utcnow().timestamp())

    await message.edit(
        content=create_warning_content(
            event_id,
            sent,
            timestamp,
        )
    )

    print(f"Registered pending withdrawal for event {event_id}.")


async def cancel_failsafe_withdrawal(bot, event_id: str):
    channel = await get_storage_channel(bot)

    if channel is None:
        return

    message, sent, pending_withdrawal = (
        await get_or_create_warning_message(channel, event_id)
    )

    if message is None or pending_withdrawal == 0:
        return

    await clear_pending_withdrawal(message, event_id, sent)


async def clear_pending_withdrawal(message, event_id: str, sent: dict):
    await message.edit(
        content=create_warning_content(event_id, sent, 0)
    )


async def process_failsafe_withdrawal(bot, event):
    channel = await get_storage_channel(bot)

    if channel is None:
        return

    warning_message, sent, pending_withdrawal = (
        await get_or_create_warning_message(
            channel,
            str(event.id),
        )
    )

    if warning_message is None or pending_withdrawal == 0:
        return

    now = discord.utils.utcnow()

    grace_seconds = FAILSAFE_GRACE_MINUTES * 60

    if now.timestamp() < pending_withdrawal + grace_seconds:
        return

    # Check whether someone has signed up again.
    active = await has_signed_up(bot, str(event.id))

    if active is None:
        return

    if active:
        await clear_pending_withdrawal(
            warning_message,
            str(event.id),
            sent,
        )
        return

    withdrawal_time = datetime.fromtimestamp(
        pending_withdrawal,
        tz=timezone.utc,
    )

    remaining_at_withdrawal = event.start_time - withdrawal_time

    # Determine the failsafe window.
    if (
        timedelta(hours=FAILSAFE_1_WINDOW_HOURS["end"])
        < remaining_at_withdrawal
        <= timedelta(hours=FAILSAFE_1_WINDOW_HOURS["start"])
    ):
        failsafe_key = "failsafe_1"

    elif (
        timedelta(0)
        < remaining_at_withdrawal
        <= timedelta(hours=FAILSAFE_2_WINDOW_HOURS)
    ):
        failsafe_key = "failsafe_2"

    else:
        await clear_pending_withdrawal(
            warning_message,
            str(event.id),
            sent,
        )
        return

    # Resolve the destination and role.
    if failsafe_key == "failsafe_1":
        regular_3h_time = event.start_time - timedelta(
            hours=WARNING_INTERVAL_HOURS["3h"]
        )

        if regular_3h_time - now <= timedelta(
            minutes=FAILSAFE_1_WARNING_BUFFER_MINUTES
        ):
            await clear_pending_withdrawal(
                warning_message,
                str(event.id),
                sent,
            )
            return

        channel_id, role_id = get_warning_destination(event, "6h")

    else:
        routing = WARNING_ROUTING["failsafe_2"]

        one_hour_warning_time = event.start_time - timedelta(
            hours=WARNING_INTERVAL_HOURS["1h"]
        )

        if now >= one_hour_warning_time:
            role_key = routing["roles"]["after_1h"]

        elif one_hour_warning_time - now > timedelta(
            minutes=FAILSAFE_2_WARNING_BUFFER_MINUTES
        ):
            role_key = routing["roles"]["before_1h"]

        else:
            await clear_pending_withdrawal(
                warning_message,
                str(event.id),
                sent,
            )
            return

        channel_id = routing["channel_id"]
        role_id = ROLE_IDS[role_key]

        channel = await get_text_channel(
            bot,
            channel_id,
            purpose="failsafe warning channel",
        )

        if channel is None:
            return

        # Final check in case someone signed up during processing.
        active = await has_signed_up(bot, str(event.id))

        if active is None:
            return

        if active:
            await clear_pending_withdrawal(
                warning_message,
                str(event.id),
                sent,
            )
            return

        timestamp = int(event.start_time.timestamp())
        role_mention = f"<@&{role_id}> " if role_id else ""
        signup_url = await get_signup_post_url(bot, event)

        if signup_url:
            content = (
                f"{role_mention}\n"
                f"‼️⚠️ **Event without hosts!** ⚠️‼️\n"
                f"-# the only sign-up has been withdrawn / changed to unavailable \n"
                f"Event: **{event.name}** - [**Open Signup**]({signup_url})\n"
                f"Start: <t:{timestamp}:s> (<t:{timestamp}:R>)"
            )
        else:
            content = (
                f"{role_mention}\n"
                f"‼️⚠️ **Event without hosts! ⚠️‼️\n"
                f"-# the only sign-up has been withdrawn / changed to unavailable \n"
                f"Event: **{event.name}**\n"
                f"Start: <t:{timestamp}:s> (<t:{timestamp}:R>)"
            )

        allowed_mentions = discord.AllowedMentions(
            roles=bool(role_id),
            users=False,
            everyone=False,
        )

        await channel.send(
            content,
            allowed_mentions=allowed_mentions,
        )

        await clear_pending_withdrawal(
            warning_message,
            str(event.id),
            sent,
        )

        print(f"Sent {failsafe_key} for event: {event.name}")