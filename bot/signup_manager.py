from bot.config import EVENT_CHANNELS, FALLBACK_CHANNEL_ID

from bot.signup.view import SignupView
from bot.signup.storage import delete_storage_message
from bot.signup.embed import create_event_embed

from bot.event_manager import find_signup_channel
from bot.reminder_manager import delete_reminder_data
from bot.warning_manager import delete_warning_data
from bot.discord_utils import get_text_channel, find_bot_message



async def find_existing_signup(channel, event_id):
    marker = f"signup-event-id:{event_id}"

    return await find_bot_message(
        channel,
        marker,
        embed_footer=True
    )

async def create_signup_post(bot, event):

    channel_id = find_signup_channel(event.name)

    channel = await get_text_channel(
        bot,
        channel_id,
        purpose="signup channel"
    )

    if channel is None:
        return

    existing = await find_existing_signup(channel, event.id)

    if existing:
        print(f"Signup already exists for event: {event.name}")
        return

    embed = create_event_embed(event)

    await channel.send(
        embed=embed,
        view=SignupView()
    )

    print(
        f"Signup created for '{event.name}' "
        f"in #{channel.name}"
    )

async def delete_signup_post(bot, event):

    channel_ids = {
        rule["channel_id"]
        for rule in EVENT_CHANNELS
    }
    channel_ids.add(FALLBACK_CHANNEL_ID)

    for channel_id in channel_ids:
        channel = await get_text_channel(
            bot,
            channel_id,
            purpose="signup channel"
        )

        if channel is None:
            continue

        message = await find_existing_signup(channel, event.id)

        if message:
            await message.delete()

            print(
                f"Signup deleted for event: {event.name} "
                f"from #{channel.name}"
            )
            break

    await delete_warning_data(bot, str(event.id))
    await delete_reminder_data(bot, str(event.id))
    await delete_storage_message(bot, str(event.id))

    print(f"Finished cleanup for event: {event.name}")
