import discord


async def get_text_channel(bot, channel_id, purpose="channel"):
    print(f"Looking for {purpose}: {channel_id}")

    channel = bot.get_channel(channel_id)

    if channel is None:
        print("Channel not found in cache. Fetching from Discord...")

        try:
            channel = await bot.fetch_channel(channel_id)
            print(f"Fetched channel: {channel.name}")

        except discord.NotFound:
            print(f"ERROR: {purpose.capitalize()} does not exist.")
            return None

        except discord.Forbidden:
            print(f"ERROR: Bot has no access to this {purpose}.")
            return None

        except discord.HTTPException as error:
            print(f"ERROR fetching {purpose}: {error}")
            return None

    if not isinstance(channel, discord.TextChannel):
        print(f"ERROR: Wrong channel type: {type(channel)}")
        return None

    print(f"{purpose.capitalize()} accessible: #{channel.name}")

    return channel

async def find_bot_message(channel, marker, *, embed_footer=False):
    async for message in channel.history(limit=500):
        if not message.author.bot:
            continue

        if embed_footer:
            matches = any(
                embed.footer
                and embed.footer.text.startswith(marker)
                for embed in message.embeds
            )
        else:
            matches = message.content.startswith(marker)

        if matches:
            return message

    return None