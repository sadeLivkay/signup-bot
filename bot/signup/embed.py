import discord

from bot.config import STATUS_INFO

def create_event_embed(event):
    start_timestamp = int(event.start_time.timestamp())

    time_text = f"Date: <t:{start_timestamp}:d>\n Start: <t:{start_timestamp}:t>"

    if event.end_time:
        end_timestamp = int(event.end_time.timestamp())
        time_text += f"   End: <t:{end_timestamp}:t>"

    embed = discord.Embed(
        title=event.name,
        description=(
            f"[open **{event.name}** description]({event.url})\n\n"
            "Select your availability using the buttons below."
        ),
        color=discord.Color.blue()
    )

    embed.add_field(name="✅ Available", value="0", inline=True)
    embed.add_field(name="❌ Unavailable", value="0", inline=True)
    embed.add_field(name="🔄 Backup", value="0", inline=True)
    embed.add_field(name="Date and time", value=time_text, inline=False)

    embed.set_footer(text=f"signup-event-id:{event.id}")

    return embed

def parse_signup_data(footer_text: str):
    marker = "signup-event-id:"

    if not footer_text.startswith(marker):
        return None

    event_id = footer_text.removeprefix(marker)

    if not event_id.isdigit():
        return None

    return event_id

def update_signup_embed(embed: discord.Embed, event_id: str, participants: dict):

    for index, (status, info) in enumerate(STATUS_INFO.items()):
        field_name = f"{info['emoji']} {info['label']}"
        count = len(participants[status])

        embed.set_field_at(
            index,
            name=field_name,
            value=str(count),
            inline=True,
        )

    embed.set_footer(text=f"signup-event-id:{event_id}")

    return embed