
GUILD_ID = 1053704883003474000

EVENT_CHANNELS = [
    {
        "keyword": "nesting",
        "channel_id": 1584220170216280124,
        "priority": 5
    },
    {
        "keyword": "migration",
        "channel_id": 1584220276944543895,
        "priority": 10
    }
]

FALLBACK_CHANNEL_ID = 1584220404543787239

MENTOR_CHANNEL_ID = 1587302444042424430

MOD_CHANNEL_ID = 1587268597250654248

ADMIN_CHANNEL_ID = 1587302517866500216

SIGNUP_DATA_CHANNEL_ID = 1584339531614785808

REMINDER_INTERVAL_HOURS = {
    "24h": 24,
    "2h": 2
}

WARNING_INTERVAL_HOURS = {
    "24h": 24,
    "6h": 6,
    "3h": 3,
    "2h": 2,
    "1h": 1,
}

FAILSAFE_GRACE_MINUTES = 5

FAILSAFE_1_WINDOW_HOURS = {
    "start": 6,
    "end": 2,
}

FAILSAFE_1_WARNING_BUFFER_MINUTES = 30

FAILSAFE_2_WINDOW_HOURS = 2

FAILSAFE_2_WARNING_BUFFER_MINUTES = 10

ROLE_IDS = {
    "Mentors": 1587284863248244847,
    "Mods": 1587284918134898969,
    "Admins": 1587284951819231474,
    "CM": 1587285150193025075,
    "Owner": 1587284973390528643
}

MENTOR_EVENT_KEYWORDS = (
    "nesting",
    "migration",
)

WARNING_ROUTING = {
    "24h": {
        "channel_id": None,
        "role": None,
    },
    "6h": {
        "mentor": {
            "channel_id": MENTOR_CHANNEL_ID,
            "role": "Mentors",
        },
        "default": {
            "channel_id": MOD_CHANNEL_ID,
            "role": "Mods",
        },
    },
    "3h": {
        "channel_id": ADMIN_CHANNEL_ID,
        "role": "Admins",
    },
    "2h": {
        "channel_id": ADMIN_CHANNEL_ID,
        "role": "CM",
    },
    "1h": {
        "channel_id": ADMIN_CHANNEL_ID,
        "role": "Owner",
    },
    "failsafe_1": {
        "mentor": {
            "channel_id": MENTOR_CHANNEL_ID,
            "role": "Mentors",
        },
        "default": {
            "channel_id": MOD_CHANNEL_ID,
            "role": "Mods",
        },
    },
    "failsafe_2": {
        "channel_id": ADMIN_CHANNEL_ID,
        "roles": {
            "before_1h": "CM",
            "after_1h": "Owner",
        },
    },
}

STATUS_INFO = {
    "available": {
        "label": "Available",
        "emoji": "✅",
        "style": "success"
    },
    "unavailable": {
        "label": "Unavailable",
        "emoji": "❌",
        "style": "danger"
    },
    "backup": {
        "label": "Backup",
        "emoji": "🔄",
        "style": "secondary"
    }
}