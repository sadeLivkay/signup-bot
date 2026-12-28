import discord

from bot.config import SIGNUP_DATA_CHANNEL_ID


async def get_storage_channel(bot):
    print(f"Looking for storage channel: {SIGNUP_DATA_CHANNEL_ID}")

    channel = bot.get_channel(SIGNUP_DATA_CHANNEL_ID)

    if channel is None:
        print("Channel not found in cache. Fetching from Discord...")

        try:
            channel = await bot.fetch_channel(SIGNUP_DATA_CHANNEL_ID)
            print(f"Fetched channel: {channel.name}")

        except discord.NotFound:
            print("ERROR: Channel ID does not exist.")
            return None

        except discord.Forbidden:
            print("ERROR: Bot has no access to this channel.")
            return None

        except discord.HTTPException as error:
            print(f"ERROR fetching channel: {error}")
            return None

    if not isinstance(channel, discord.TextChannel):
        print(f"ERROR: Wrong channel type: {type(channel)}")
        return None

    print(f"Storage channel accessible: #{channel.name}")
    return channel


async def find_storage_message(channel, event_id: str):
    marker = f"signup-data-event-id:{event_id}"

    async for message in channel.history(limit=500):
        if message.author.bot and message.content.startswith(marker):
            return message

    return None


def create_storage_content(event_id: str, participants: dict) -> str:
    return (
        f"signup-data-event-id:{event_id}"
        f"|a:{','.join(map(str, participants['available']))}"
        f"|u:{','.join(map(str, participants['unavailable']))}"
        f"|b:{','.join(map(str, participants['backup']))}"
    )


def parse_storage_content(content: str):
    if not content.startswith("signup-data-event-id:"):
        return None

    parts = content.split("|")
    event_id = parts[0].removeprefix("signup-data-event-id:")

    participants = {
        "available": [],
        "unavailable": [],
        "backup": [],
    }

    key_mapping = {
        "a": "available",
        "u": "unavailable",
        "b": "backup",
    }

    for part in parts[1:]:
        if ":" not in part:
            continue

        key, value = part.split(":", 1)

        if key in key_mapping and value:
            participants[key_mapping[key]] = [
                int(user_id)
                for user_id in value.split(",")
                if user_id.isdigit()
            ]

    return event_id, participants


async def create_storage_message(channel, event_id: str, participants: dict):
    content = create_storage_content(event_id, participants)
    return await channel.send(content)


async def update_storage_message(message, event_id: str, participants: dict):
    content = create_storage_content(event_id, participants)
    await message.edit(content=content)


async def delete_storage_message(bot, event_id: str):
    channel = await get_storage_channel(bot)

    if channel is None:
        return

    message = await find_storage_message(channel, event_id)

    if message:
        await message.delete()
        print(f"Deleted storage data for event {event_id}.")


async def get_or_create_storage_message(bot, event_id: str):
    channel = await get_storage_channel(bot)

    if channel is None:
        return None, None

    message = await find_storage_message(channel, event_id)

    if message:
        result = parse_storage_content(message.content)

        if result is None:
            print(f"ERROR: Invalid storage data for event {event_id}.")
            return None, None

        return message, result[1]

    participants = {
        "available": [],
        "unavailable": [],
        "backup": [],
    }

    message = await create_storage_message(channel, event_id, participants)

    print(f"Created storage data for event {event_id}.")

    return message, participants