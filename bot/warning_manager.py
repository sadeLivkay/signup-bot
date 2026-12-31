import discord

from discord.ext import tasks
from datetime import timedelta
from bot.event_manager import find_signup_channel
from bot.signup.storage import (
    get_storage_channel,
    get_or_create_storage_message,
)
from bot.discord_utils import find_bot_message, get_text_channel
from bot.config import (
    WARNING_INTERVAL_HOURS,
    WARNING_ROUTING,
    MENTOR_EVENT_KEYWORDS,
    ROLE_IDS,
)

WARNING_INTERVALS = {
    key: timedelta(hours=hours)
    for key, hours in WARNING_INTERVAL_HOURS.items()
}


def create_warning_content(
    event_id: str,
    sent: dict,
    pending_withdrawal: int = 0,
) -> str:
    intervals = "|".join(
        f"{key}:{int(sent[key])}"
        for key in WARNING_INTERVALS
    )

    return (
        f"signup-warning-event-id:{event_id}"
        f"|{intervals}"
        f"|withdrawal:{pending_withdrawal}"
    )


def parse_warning_content(content: str):
    marker = "signup-warning-event-id:"

    if not content.startswith(marker):
        return None

    parts = content.split("|")
    event_id = parts[0].removeprefix(marker)

    if not event_id.isdigit():
        return None

    sent = {
        key: False
        for key in WARNING_INTERVALS
    }

    pending_withdrawal = 0

    for part in parts[1:]:
        if ":" not in part:
            continue

        key, value = part.split(":", 1)

        if key in sent:
            sent[key] = value == "1"

        elif key == "withdrawal" and value.isdigit():
            pending_withdrawal = int(value)

    return event_id, sent, pending_withdrawal


async def find_warning_message(channel, event_id: str):
    marker = f"signup-warning-event-id:{event_id}"
    return await find_bot_message(channel, marker)


async def get_or_create_warning_message(channel, event_id: str):
    message = await find_warning_message(channel, event_id)

    if message:
        result = parse_warning_content(message.content)

        if result is None:
            print(f"ERROR: Invalid warning tracking for event {event_id}.")
            return None, None, 0

        return message, result[1], result[2]

    sent = {
        key: False
        for key in WARNING_INTERVALS
    }

    message = await channel.send(
        create_warning_content(event_id, sent)
    )

    print(f"Created warning tracking for event {event_id}.")

    return message, sent, 0


async def update_warning_message(message, event_id: str, sent: dict):
    await message.edit(
        content=create_warning_content(event_id, sent)
    )


async def delete_warning_data(bot, event_id: str):
    channel = await get_storage_channel(bot)

    if channel is None:
        return

    message = await find_warning_message(channel, event_id)

    if message:
        await message.delete()
        print(f"Deleted warning tracking for event {event_id}.")

async def has_signed_up(bot, event_id: str):
    storage_message, participants = (
        await get_or_create_storage_message(
            bot,
            event_id,
        )
    )

    if storage_message is None:
        print(f"ERROR: Cannot read signup data for event {event_id}.")
        return None

    return bool(
        participants["available"]
        or participants["backup"]
    )

def get_warning_destination(event, warning_key: str):
    routing = WARNING_ROUTING[warning_key]

    if warning_key == "24h":
        return find_signup_channel(event.name), None

    if warning_key == "6h":
        title = event.name.casefold()

        is_mentor_event = any(
            keyword.casefold() in title
            for keyword in MENTOR_EVENT_KEYWORDS
        )

        routing = routing["mentor" if is_mentor_event else "default"]

    channel_id = routing["channel_id"]
    role_id = ROLE_IDS[routing["role"]] if routing["role"] else None

    return channel_id, role_id

async def send_event_warning(bot, event, warning_key: str):
    storage_channel = await get_storage_channel(bot)

    if storage_channel is None:
        return

    warning_message, sent, _ = await get_or_create_warning_message(
        storage_channel,
        str(event.id),
    )

    if warning_message is None:
        return

    if sent[warning_key]:
        return

    has_participants = await has_signed_up(bot, str(event.id))

    if has_participants is None or has_participants:
        return

    channel_id, role_id = get_warning_destination(event, warning_key)

    channel = await get_text_channel(
        bot,
        channel_id,
        purpose="warning channel",
    )

    if channel is None:
        return

    timestamp = int(event.start_time.timestamp())

    role_mention = f"<@&{role_id}> " if role_id else ""

    signup_url = await get_signup_post_url(bot, event)

    if signup_url:
        content = (
            f"{role_mention}\n"
            f"‼️⚠️ **Event without hosts!** ⚠️‼️\n"
            f"Event: **{event.name}** - [**Open Signup**]({signup_url})\n"
            f"Start: <t:{timestamp}:s> (<t:{timestamp}:R>)"
        )
    else:
        content = (
            f"{role_mention} \n"
            f"‼️⚠️ **Event without hosts!** ⚠️‼️\n"
            f"Event: **{event.name}** \n"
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

    sent[warning_key] = True

    await update_warning_message(
        warning_message,
        str(event.id),
        sent,
    )

    print(f"Sent {warning_key} warning for event: {event.name}")


async def get_signup_post_url(bot, event):
    channel_id = find_signup_channel(event.name)

    channel = await get_text_channel(
        bot,
        channel_id,
        purpose="signup channel",
    )

    if channel is None:
        return None

    marker = f"signup-event-id:{event.id}"

    message = await find_bot_message(
        channel,
        marker,
        embed_footer=True,
    )

    return message.jump_url if message else None


@tasks.loop(minutes=1)
async def warning_scheduler(bot):
    await bot.wait_until_ready()
    from bot.failsafe_manager import process_failsafe_withdrawal

    guild = bot.get_guild(bot.guild_id)

    if guild is None:
        return

    try:
        events = await guild.fetch_scheduled_events(with_counts=False)
    except discord.HTTPException as error:
        print(f"ERROR fetching events for warnings: {error}")
        return

    now = discord.utils.utcnow()

    for event in events:
        if event.status != discord.EventStatus.scheduled:
            continue

        for warning_key, interval in WARNING_INTERVALS.items():
            warning_time = event.start_time - interval

            if warning_time <= now < warning_time + timedelta(minutes=2):
                try:
                    await send_event_warning(
                        bot,
                        event,
                        warning_key,
                    )
                except Exception as error:
                    print(
                        f"ERROR sending {warning_key} warning "
                        f"for {event.name}: {error}"
                    )
        try:
            await process_failsafe_withdrawal(bot, event)
        except Exception as error:
            print(
                f"ERROR processing failsafe withdrawal "
                f"for {event.name}: {error}"
            )


def start_warning_scheduler(bot):
    if not warning_scheduler.is_running():
        warning_scheduler.start(bot)
        print("Warning scheduler started.")