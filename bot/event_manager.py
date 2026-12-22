from bot.config import EVENT_CHANNELS, FALLBACK_CHANNEL_ID

def find_signup_channel(event_title: str) -> int:
    title = event_title.casefold()

    matches = [
        rule
        for rule in EVENT_CHANNELS
        if rule["keyword"].casefold() in title
    ]

    if not matches:
        return FALLBACK_CHANNEL_ID

    matches.sort(key=lambda rule: rule["priority"])

    return matches[0]["channel_id"]