from bot.event_manager import find_signup_channel

tests = [
    "Weekly Nesting Event",
    "Nesting Maiasaurus",
    "Weekly Migration Event",
    "Migration Event",
    "Shield Wall",
    "Beipi Bash",
    "Herrera Nesting"
]

for title in tests:
    channel = find_signup_channel(title)
    print(f"{title} -> {channel}")