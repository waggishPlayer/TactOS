"""
sync.py — Tacura v3.0 Website Sync (Firebase Realtime Database)

Pushes session stats to Firebase after each session.
The website reads from Firebase and shows live progress.

ZERO device config needed — just set FIREBASE_URL env var once.
Firebase Realtime Database is free up to 1GB stored / 10GB/month transfer.

SETUP (one-time, 5 minutes):
  1. Go to console.firebase.google.com → New project "tacura"
  2. Build → Realtime Database → Create database → Start in test mode
  3. Copy the URL (e.g. https://tacura-default-rtdb.firebaseio.com)
  4. Add to /home/pi/.bashrc:
       export FIREBASE_URL=https://tacura-XXXX-rtdb.firebaseio.com
  5. Done. No SDK, no auth needed in test mode.

DATA SCHEMA in Firebase:
  /sessions/{timestamp}:
    user_name: str
    mode: str              (learning / quiz / notes / web)
    duration_s: int
    quiz_score: int
    quiz_level: int
    letters_practiced: int
    notes_saved: int
    web_searches: int
    device_id: str         (hostname)

  /profile/{device_id}:
    user_name: str
    quiz_level: int
    quiz_score: int
    quiz_best_streak: int
    total_attempts: int
    last_seen: str         (ISO date)
"""

import os
import socket
import logging
import datetime
import threading
import requests

log = logging.getLogger("tacura.sync")

FIREBASE_URL = os.environ.get("FIREBASE_URL", "").rstrip("/")
DEVICE_ID    = socket.gethostname()


def _post(path: str, data: dict):
    """Fire-and-forget POST to Firebase. Silently ignores errors."""
    if not FIREBASE_URL:
        log.debug("Firebase URL not set — sync skipped")
        return
    url = f"{FIREBASE_URL}{path}.json"
    try:
        r = requests.put(url, json=data, timeout=5)
        r.raise_for_status()
        log.info(f"Synced to Firebase: {path}")
    except Exception as e:
        log.warning(f"Firebase sync failed: {e}")


def push_session(profile: dict, stats: dict):
    """
    Call at end of each activity.
    Runs in a background thread — never blocks the main loop.

    stats: {
        mode: str,
        duration_s: int,
        letters_practiced: int,
        notes_saved: int,
        web_searches: int,
    }
    """
    def _run():
        now = datetime.datetime.utcnow()
        ts  = now.strftime("%Y%m%dT%H%M%SZ")

        session_data = {
            "user_name":          profile.get("user_name", "Student"),
            "mode":               stats.get("mode", "unknown"),
            "duration_s":         stats.get("duration_s", 0),
            "quiz_score":         profile.get("quiz_score", 0),
            "quiz_level":         profile.get("quiz_level", 1),
            "quiz_best_streak":   profile.get("quiz_best_streak", 0),
            "letters_practiced":  stats.get("letters_practiced", 0),
            "notes_saved":        stats.get("notes_saved", 0),
            "web_searches":       stats.get("web_searches", 0),
            "device_id":          DEVICE_ID,
            "timestamp":          now.isoformat(),
        }
        _post(f"/sessions/{ts}", session_data)

        # Update live profile
        profile_data = {
            "user_name":        profile.get("user_name", "Student"),
            "quiz_level":       profile.get("quiz_level", 1),
            "quiz_score":       profile.get("quiz_score", 0),
            "quiz_best_streak": profile.get("quiz_best_streak", 0),
            "total_attempts":   profile.get("total_attempts", 0),
            "last_seen":        now.date().isoformat(),
        }
        _post(f"/profile/{DEVICE_ID}", profile_data)

    threading.Thread(target=_run, daemon=True).start()


def push_event(event_name: str, data: dict):
    """
    Push a single real-time event (e.g. quiz_correct, note_saved).
    Used by the website to show a live activity feed.
    """
    def _run():
        now = datetime.datetime.utcnow()
        payload = {
            "event":     event_name,
            "device_id": DEVICE_ID,
            "timestamp": now.isoformat(),
            **data,
        }
        ts = now.strftime("%Y%m%dT%H%M%S%fZ")
        _post(f"/events/{ts}", payload)

    threading.Thread(target=_run, daemon=True).start()
