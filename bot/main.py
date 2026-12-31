import os
import discord

from dotenv import load_dotenv
from bot.signup_manager import (
    create_signup_post,
    delete_signup_post
)
from bot.signup.view import SignupView
from bot.reminder_manager import start_reminder_scheduler
from bot.config import GUILD_ID
from bot.warning_manager import start_warning_scheduler

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")


class SignupBot(discord.Client):

    def __init__(self):
        intents = discord.Intents.default()
        intents.guilds = True
        super().__init__(intents=intents)

        self.startup_sync_complete = False

        self.guild_id = GUILD_ID

    async def setup_hook(self):
        self.add_view(SignupView())

        start_reminder_scheduler(self)
        start_warning_scheduler(self)
        
        print("Persistent signup buttons registered.")
        print("Bot setup completed.")

    async def on_ready(self):
        print(f"Logged in as: {self.user}")
        print(f"Bot ID: {self.user.id}")

        if self.startup_sync_complete:
            return

        guild = self.get_guild(self.guild_id)

        if guild is None:
            print(
                f"WARNING: Server with ID {self.guild_id} not found. "
                "Startup synchronization skipped."
            )
            return
            
        print(f"Connected to server: {guild.name}")
        
        self.startup_sync_complete = await self.sync_scheduled_events(guild)
        
    async def on_scheduled_event_create(self, event):
        print(f"New event: {event.name}")
        print(f"Start: {event.start_time}")

        await create_signup_post(self, event)

    async def on_scheduled_event_update(self, before, after):
        if after.status == discord.EventStatus.cancelled:
            print(f"Event cancelled: {after.name}")
            await delete_signup_post(self, after)
            return

        print(f"Event updated: {after.name}")
        print(f"New start: {after.start_time}")

    async def on_scheduled_event_delete(self, event):
        print(f"Event deleted: {event.name}")

        await delete_signup_post(self, event)

    async def sync_scheduled_events(self, guild):
        print("Synchronizing existing scheduled events...")

        try:
            events = await guild.fetch_scheduled_events(with_counts=False)
        except discord.Forbidden:
            print(
                "ERROR: Bot cannot retrieve scheduled events "
                "Check its server permissions."
            )
            return False
        except discord.HTTPException as error:
            print(f"ERROR fetching scheduled events: {error}")
            return False

        upcoming_events = [
            event
            for event in events
            if event.status == discord.EventStatus.scheduled
        ]

        sync_success = True

        print(f"Found {len(upcoming_events)} upcoming scheduled events.")

        for event in upcoming_events:
            print(f"Checking event: {event.name}")

            try:
                await create_signup_post(self, event)
            except discord.HTTPException as error:
                print(f"ERROR creating signup for '{event.name}': {error}")
                sync_success = False
            except Exception as error:
                print(f"UNEXPECTED ERROR processing '{event.name}': {error}")
                sync_success = False

        if sync_success:
            print("Scheduled event synchronization completed.")
        else:
            print("Scheduled event synchronization completed with errors.")
        
        return sync_success


if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing from .env")

bot = SignupBot()
bot.run(TOKEN)
