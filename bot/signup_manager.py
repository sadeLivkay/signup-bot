import discord

from bot.config import(
    EVENT_CHANNELS,
    FALLBACK_CHANNEL_ID
)

from bot.reaction_manager import (
    SignupView,
    delete_storage_message
)

from bot.event_manager import find_signup_channel

from bot.reminder_manager import delete_reminder_data

def create_event_embed(event):
    start_timestamp = int(event.start_time.timestamp())

    time_text = f"<t:{start_timestamp}:F>"

    if event.end_time:
        end_timestamp = int(event.end_time.timestamp())
        time_text += f"\nUntil <t:{end_timestamp}:t>"

    embed = discord.Embed(
        title=event.name,
        description="Select your availability using the buttons below.",
        color=discord.Color.blue()
    )

    embed.add_field(
        name="🟢 Available",
        value="0",
        inline=True
    )
    embed.add_field(
        name="🔴 Unavailable",
        value="0",
        inline=True
    )
    embed.add_field(
        name="🟡 Bench",
        value="0",
        inline=True
    )

    embed.add_field(
        name="Date and time",
        value=time_text,
        inline=False
    )

    embed.set_footer(
        text=f"signup-event-id:{event.id}|a:|u:|b:"
    )

    return embed

async def find_existing_signup(channel, event_id, bot_user_id):
    marker = f"signup-event-id:{event_id}"

    async for message in channel.history(limit=500):

        if message.author.id != bot_user_id:
            continue

        for embed in message.embeds:
            if embed.footer and embed.footer.text.startswith(marker):
                return message

    return None

async def create_signup_post(bot, event):

    channel_id = find_signup_channel(event.name)

    channel = bot.get_channel(channel_id)

    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except discord.NotFound:
            print(f"Signup channel not found: {channel_id}")
            return

    if not isinstance(channel, discord.TextChannel):
        print(f"Invalid signup channel: {channel_id}")
        return

    existing = await find_existing_signup(channel, event.id, bot.user.id)

    if existing:
        print(f"Signup already exists for event: {event.name}")
        return

    embed = create_event_embed(event)

    message = await channel.send(
        embed=embed,
        view=SignupView()
    )

    print(
        f"Signup created for '{event.name}' "
        f"in #{channel.name}"
    )

async def delete_signup_post(bot,event):

    channel_ids = set()

    for rule in EVENT_CHANNELS:
        channel_ids.add(rule["channel_id"])

    channel_ids.add(FALLBACK_CHANNEL_ID)

    for channel_id in channel_ids:

        channel = bot.get_channel(channel_id)

        if channel is None:
            try:
                channel = await bot.fetch_channel(channel_id)
            except discord.NotFound:
                continue

        if not isinstance(channel, discord.TextChannel):
            continue

        message = await find_existing_signup(channel, event.id, bot.user.id)

        if message:
            await message.delete()

            await delete_storage_message(bot, str(event.id))
            await delete_reminder_data(bot, str(event.id))

            print(
                f"Signup deleted for event: {event.name}"
                f"from #{channel.name}"
            )
            return
        
    await delete_storage_message(bot, str(event.id))
    await delete_reminder_data(bot, str(event.id))

    print(f"No signup message found for deleted event: {event.name}")
