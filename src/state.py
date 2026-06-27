import json
import os

PROFILE_PATH = "/home/pi/tacura/data/learner_profile.json"

DEFAULT_PROFILE = {
    "user_name": "Student",
    "current_level": 1,
    "current_letter_index": 0,
    "mastery": {},
    "total_attempts": 0
}

def load_profile():
    if not os.path.exists(PROFILE_PATH):
        save_profile(DEFAULT_PROFILE)
        return DEFAULT_PROFILE
    with open(PROFILE_PATH, 'r') as f:
        return json.load(f)

def save_profile(profile):
    # Ensure directory exists
    os.makedirs(os.path.dirname(PROFILE_PATH), exist_ok=True)
    with open(PROFILE_PATH, 'w') as f:
        json.dump(profile, f, indent=2)
    # Force write to disk to prevent corruption during power loss
    os.sync()

if __name__ == "__main__":
    p = load_profile()
    print(f"Loaded profile for: {p['user_name']}")
