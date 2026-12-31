import asyncio
import discord

from bot.config import STATUS_INFO
from bot.signup.storage import (
    get_or_create_storage_message,
    update_storage_message,
)
from bot.signup.embed import (
    parse_signup_data,
    update_signup_embed,
)

from bot.failsafe_manager import (
    register_failsafe_withdrawal,
    cancel_failsafe_withdrawal,
)


class SignupView(discord.ui.View):
    
    _locks = {}

    def __init__(self):
        super().__init__(timeout=None)

    def get_message_lock(self, message_id: int):
        if message_id not in self._locks:
            self._locks[message_id] = asyncio.Lock()

        return self._locks[message_id]

    def get_signup_data(self, interaction: discord.Interaction):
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
            result = self.get_signup_data(interaction)

            if result is None:
                await interaction.followup.send(
                    "This message is not a valid signup panel.",
                    ephemeral=True,
                )
                return

            event_id = result

            storage_message, participants = (
                await get_or_create_storage_message(interaction.client, event_id)
            )

            if storage_message is None:
                await interaction.followup.send(
                    "Could not access the signup data storage.",
                    ephemeral=True,
                )
                return

            user_id = interaction.user.id
            current_status = None

            had_active_participants = bool(
                participants["available"] or participants["backup"]
            )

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

            has_active_participants = bool(
                participants["available"] or participants["backup"]
            )

            last_participant_withdrew = (
                had_active_participants and not has_active_participants
            )

            await update_storage_message(
                storage_message,
                event_id,
                participants,
            )

            if last_participant_withdrew:
                await register_failsafe_withdrawal(
                    interaction.client,
                    event_id,
                )

            elif has_active_participants:
                await cancel_failsafe_withdrawal(
                    interaction.client,
                    event_id,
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
        if not interaction.message:
            await interaction.response.send_message(
                "Could not find the signup message.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)

        message_id = interaction.message.id
        lock = self.get_message_lock(message_id)

        async with lock:
            result = self.get_signup_data(interaction)

            if result is None:
                await interaction.followup.send(
                    "This message is not a valid signup panel.",
                    ephemeral=True,
                )
                return

            event_id = result

            storage_message, participants = (
                await get_or_create_storage_message(
                    interaction.client,
                    event_id,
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

            for user_id in user_ids[:10]:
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