import discord

from bot.config import STATUS_INFO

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