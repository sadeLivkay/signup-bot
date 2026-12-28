import asyncio
import discord

from bot.config import (
    STATUS_INFO,
    SIGNUP_DATA_CHANNEL_ID
)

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

async def get_or_create_storage_message(
    bot,
    event_id: str,
    fallback_participants: dict,
):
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

    message = await create_storage_message(
        channel,
        event_id,
        fallback_participants,
    )

    print(f"Created storage data for event {event_id}.")

    return message, fallback_participants



def parse_signup_data(footer_text: str):
    
    if not footer_text.startswith("signup-event-id:"):
        return None

    parts = footer_text.split("|")
    event_id = parts[0].removeprefix("signup-event-id:")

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

        if key not in key_mapping:
            continue

        status = key_mapping[key]

        if value:
            participants[status] = [
                int(user_id)
                for user_id in value.split(",")
                if user_id.isdigit()
            ]

    return event_id, participants


def create_signup_footer(event_id: str, participants: dict) -> str:
    
    return (
        f"signup-event-id:{event_id}"
        f"|a:{','.join(map(str, participants['available']))}"
        f"|u:{','.join(map(str, participants['unavailable']))}"
        f"|b:{','.join(map(str, participants['backup']))}"
    )


def update_signup_embed(embed: discord.Embed, event_id: str, participants: dict):

    for status, info in STATUS_INFO.items():
        field_name = f"{info['emoji']} {info['label']}"
        count = len(participants[status])

        existing_index = next(
            (
                index
                for index, field in enumerate(embed.fields)
                if field.name == field_name
            ),
            None,
        )

        if existing_index is None:
            embed.add_field(
                name=field_name,
                value=str(count),
                inline=True,
            )
        else:
            embed.set_field_at(
                existing_index,
                name=field_name,
                value=str(count),
                inline=True,
            )

    embed.set_footer(
        text=f"signup-event-id:{event_id}"
    )

    return embed


class SignupView(discord.ui.View):
    
    _locks = {}

    def __init__(self):
        super().__init__(timeout=None)

    def get_message_lock(self, message_id: int):
        if message_id not in self._locks:
            self._locks[message_id] = asyncio.Lock()

        return self._locks[message_id]

    async def get_signup_data(self, interaction: discord.Interaction):
        if not interaction.message or not interaction.message.embeds:
            return None

        embed = interaction.message.embeds[0]
        footer = embed.footer.text if embed.footer else ""

        return parse_signup_data(footer)

    async def select_status(
        self,
        interaction: discord.Interaction,
        selected_status: str,
    ):
        if not interaction.message:
            await interaction.response.send_message(
               "Could not find the signup message.",
             ephemeral=True,
            )
            return

        message_id = interaction.message.id
        lock = self.get_message_lock(message_id)

        await interaction.response.defer(ephemeral=True)

        async with lock:
            result = await self.get_signup_data(interaction)

            if result is None:
                await interaction.followup.send(
                    "This message is not a valid signup panel.",
                    ephemeral=True,
                )
                return

            event_id, fallback_participants = result

            storage_message, participants = (
                await get_or_create_storage_message(
                    interaction.client,
                    event_id,
                    fallback_participants,
                )
            )

            if storage_message is None:
                await interaction.followup.send(
                    "Could not access the signup data storage.",
                    ephemeral=True,
                )
                return

            user_id = interaction.user.id
            current_status = None

            for status, user_ids in participants.items():
                if user_id in user_ids:
                    current_status = status
                    break

            if current_status == selected_status:
                participants[selected_status].remove(user_id)
                response_text = "Your signup has been withdrawn."

            else:
                for user_ids in participants.values():
                    if user_id in user_ids:
                        user_ids.remove(user_id)

                participants[selected_status].append(user_id)

                response_text = (
                    f"Your status is now "
                    f"**{STATUS_INFO[selected_status]['label']}**."
                )

            await update_storage_message(
                storage_message,
                event_id,
                participants,
            )

            embed = interaction.message.embeds[0].copy()
            update_signup_embed(embed, event_id, participants)

            await interaction.message.edit(
                embed=embed,
                view=self,
            )

        await interaction.followup.send(
            response_text,
            ephemeral=True,
        )

    async def show_participants(
        self,
        interaction: discord.Interaction,
        selected_status: str,
    ):
        await interaction.response.defer(ephemeral=True)

        result = await self.get_signup_data(interaction)

        if result is None:
            await interaction.followup.send(
                "This message is not a valid signup panel.",
                ephemeral=True,
            )
            return

        event_id, fallback_participants = result

        storage_message, participants = (
            await get_or_create_storage_message(
                interaction.client,
                event_id,
                fallback_participants,
            )
        )

        if storage_message is None:
            await interaction.followup.send(
                "Could not access the signup data storage.",
                ephemeral=True,
            )
            return

        embed = interaction.message.embeds[0].copy()
        update_signup_embed(embed, event_id, participants)

        await interaction.message.edit(
            embed=embed,
            view=self,
        )

        user_ids = participants[selected_status]

        if not user_ids:
            content = (
                f"**{STATUS_INFO[selected_status]['label']}**\n"
                "Nobody has signed up for this status yet."
            )
        else:
            guild = interaction.guild
            names = []

            for user_id in user_ids[:60]:
                member = guild.get_member(user_id) if guild else None

                if member is None and guild:
                    try:
                        member = await guild.fetch_member(user_id)
                    except discord.NotFound:
                        member = None
                    except discord.HTTPException:
                        member = None

                if member:
                    names.append(member.display_name)
                else:
                    names.append(f"Unknown user ({user_id})")

            content = (
                f"**{STATUS_INFO[selected_status]['label']} "
                f"({len(user_ids)})**\n"
                + "\n".join(f"• {name}" for name in names)
            )

            if len(user_ids) > len(names):
                content += (
                    f"\n\nAnd {len(user_ids) - len(names)} "
                    "more participant(s)."
                )

        await interaction.followup.send(
            content,
            ephemeral=True,
        )

    # Status selection buttons

    @discord.ui.button(
        label="✅ Available",
        style=discord.ButtonStyle.success,
        custom_id="signup:select:available",
        row=0,
    )
    async def available_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await self.select_status(interaction, "available")

    @discord.ui.button(
        label="❌ Unavailable",
        style=discord.ButtonStyle.danger,
        custom_id="signup:select:unavailable",
        row=0,
    )
    async def unavailable_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await self.select_status(interaction, "unavailable")

    @discord.ui.button(
        label="🔄 Backup",
        style=discord.ButtonStyle.secondary,
        custom_id="signup:select:backup",
        row=0,
    )
    async def backup_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await self.select_status(interaction, "backup")

    @discord.ui.button(
        label="View Available",
        style=discord.ButtonStyle.secondary,
        custom_id="signup:list:available",
        row=1,
    )
    async def view_available_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await self.show_participants(interaction, "available")

    @discord.ui.button(
        label="View Unavailable",
        style=discord.ButtonStyle.secondary,
        custom_id="signup:list:unavailable",
        row=1,
    )
    async def view_unavailable_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await self.show_participants(interaction, "unavailable")

    @discord.ui.button(
        label="View Backup",
        style=discord.ButtonStyle.secondary,
        custom_id="signup:list:backup",
        row=1,
    )
    async def view_backup_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        await self.show_participants(interaction, "backup")