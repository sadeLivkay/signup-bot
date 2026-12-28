import discord
from discord.ext import tasks

from datetime import timedelta

from bot.reaction_manager import (
    get_storage_channel,
    get_or_create_storage_message,
    parse_storage_content
)

from bot.event_manager import find_signup_channel

from bot.config import REMINDER_INTERVAL_HOURS

REMINDER_INTERVALS = {
    key: timedelta(hours=hours)
    for key, hours in REMINDER_INTERVAL_HOURS.items()
}

async def find_reminder_message(channel, event_id: str):
    marker = f"signup-reminder-event-id:{event_id}"

    async for message in channel.history(limit=500):
        if message.author.bot and message.content.startswith(marker):
            return message

    return None


def create_reminder_content(event_id: str, sent: dict) -> str:
    return (
        f"signup-reminder-event-id:{event_id}"
        f"|24h:{int(sent['24h'])}"
        f"|2h:{int(sent['2h'])}"
    )


def parse_reminder_content(content: str):
    if not content.startswith("signup-reminder-event-id:"):
        return None

    parts = content.split("|")
    event_id = parts[0].removeprefix("signup-reminder-event-id:")

    sent = {
        "24h": False,
        "2h": False
    }

    for part in parts[1:]:
        if ":" not in part:
            continue

        key, value = part.split(":", 1)

        if key in sent:
            sent[key] = value == "1"

    return event_id, sent


async def get_or_create_reminder_message(channel, event_id: str):
    message = await find_reminder_message(channel, event_id)

    if message:
        result = parse_reminder_content(message.content)

        if result is None:
            return None, None

        return message, result[1]

    sent = {
        "24h": False,
        "2h": False
    }

    message = await channel.send(
        create_reminder_content(event_id, sent)
    )

    print(f"Created reminder tracking for event {event_id}.")

    return message, sent


async def update_reminder_message(message, event_id: str, sent: dict):
    await message.edit(
        content=create_reminder_content(event_id, sent)
    )


async def delete_reminder_data(bot, event_id: str):
    channel = await get_storage_channel(bot)

    if channel is None:
        return

    message = await find_reminder_message(channel, event_id)

    if message:
        await message.delete()
        print(f"Deleted reminder tracking for event {event_id}.")


async def send_event_reminder(bot, event, reminder_key: str):
    event_id = str(event.id)

    storage_channel = await get_storage_channel(bot)

    if storage_channel is None:
        print("ERROR: Cannot access reminder storage.")
        return

    reminder_message, sent = await get_or_create_reminder_message(
        storage_channel,
        event_id
    )

    if reminder_message is None:
        print(f"ERROR: Cannot read reminder tracking for {event.name}.")
        return

    if sent[reminder_key]:
        return

    participant_message, participants = (
        await get_or_create_storage_message(
            bot,
            event_id,
            {
                "available": [],
                "unavailable": [],
                "bench": []
            }
        )
    )

    if participant_message is None:
        print(f"ERROR: Cannot read participants for {event.name}.")
        return

    user_ids = sorted(
        set(
            participants["available"]
            + participants["bench"]
        )
    )

    channel_id = find_signup_channel(event.name)
    channel = bot.get_channel(channel_id)

    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except discord.NotFound:
            print(f"ERROR: Reminder channel not found: {channel_id}")
            return
        except discord.Forbidden:
            print(f"ERROR: No access to reminder channel: {channel_id}")
            return
        except discord.HTTPException as error:
            print(f"ERROR fetching reminder channel: {error}")
            return

    if not isinstance(channel, discord.TextChannel):
        print(f"ERROR: Invalid reminder channel: {channel_id}")
        return

    start_timestamp = int(event.start_time.timestamp())

    reminder_label = (
        "24-hour reminder"
        if reminder_key == "24h"
        else "2-hour reminder"
    )

    if user_ids:
        mentions = " ".join(
            f"<@{user_id}>" for user_id in user_ids
        )
    else:
        mentions = "Nobody is currently signed up as Available or Bench."

    content = (
        f"**{reminder_label}: {event.name}**\n"
        f"The event starts <t:{start_timestamp}:R> "
        f"(<t:{start_timestamp}:F>).\n\n"
        f"{mentions}"
    )

    # Mark as sent only after Discord successfully accepts the message.
    try:
        await channel.send(
            content,
            allowed_mentions=discord.AllowedMentions(
                users=True,
                roles=False,
                everyone=False
            )
        )
    except discord.Forbidden:
        print(f"ERROR: Cannot send reminder for {event.name}.")
        return
    except discord.HTTPException as error:
        print(f"ERROR sending reminder for {event.name}: {error}")
        return

    sent[reminder_key] = True

    await update_reminder_message(
        reminder_message,
        event_id,
        sent
    )

    print(
        f"Sent {reminder_label} for '{event.name}' "
        f"to {len(user_ids)} participant(s)."
    )


@tasks.loop(minutes=1)
async def reminder_scheduler(bot):
    await bot.wait_until_ready()

    guild = bot.get_guild(bot.guild_id)

    if guild is None:
        return

    try:
        events = await guild.fetch_scheduled_events(with_counts=False)
    except discord.HTTPException as error:
        print(f"ERROR fetching events for reminders: {error}")
        return

    now = discord.utils.utcnow()

    for event in events:
        if event.status != discord.EventStatus.scheduled:
            continue

        for reminder_key, interval in REMINDER_INTERVALS.items():
            reminder_time = event.start_time - interval

            if reminder_time <= now < reminder_time + timedelta(minutes=2):
                try:
                    await send_event_reminder(
                        bot,
                        event,
                        reminder_key
                    )
                except Exception as error:
                    print(
                        f"ERROR processing reminder for "
                        f"'{event.name}': {error}"
                    )


def start_reminder_scheduler(bot):
    if reminder_scheduler.is_running():
        print("Reminder scheduler is already running.")
        return

    reminder_scheduler.start(bot)

    print("Reminder scheduler started.")