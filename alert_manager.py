"""
Alert Manager — Twilio WhatsApp
Sends WhatsApp messages with optional image attachments.
Includes cooldown to prevent alert flooding.
"""

import time
import io
import base64
import numpy as np
from datetime import datetime
from PIL import Image

try:
    from twilio.rest import Client as TwilioClient
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False
    print("[AlertManager] Twilio not installed. Run: pip install twilio")


class AlertManager:
    def __init__(self, account_sid: str, auth_token: str, from_number: str, to_number: str,
                 cooldown_seconds: int = 60):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number   # e.g. "whatsapp:+14155238886"
        self.to_number = to_number       # e.g. "+919876543210"
        self.cooldown = cooldown_seconds
        self._last_sent: dict = {}       # message_key -> timestamp
        self.client = None
        self._init_client()

    def _init_client(self):
        if not TWILIO_AVAILABLE:
            return
        if self.account_sid and self.auth_token:
            try:
                self.client = TwilioClient(self.account_sid, self.auth_token)
                print("[AlertManager] Twilio client initialized.")
            except Exception as e:
                print(f"[AlertManager] Twilio init failed: {e}")

    def _format_to(self) -> str:
        num = self.to_number.strip()
        if not num.startswith("whatsapp:"):
            return f"whatsapp:{num}"
        return num

    def _can_send(self, key: str) -> bool:
        last = self._last_sent.get(key, 0)
        return (time.time() - last) >= self.cooldown

    def _mark_sent(self, key: str):
        self._last_sent[key] = time.time()

    def send_whatsapp(self, message: str, frame_rgb: np.ndarray = None, key: str = None) -> bool:
        """
        Send a WhatsApp message. Optionally attach a snapshot.
        key: cooldown key (use same key to avoid flooding same alert type).
        """
        if key is None:
            key = message[:40]

        if not self._can_send(key):
            print(f"[AlertManager] Cooldown active for: {key}")
            return False

        timestamp = datetime.now().strftime("%d %b %Y, %H:%M:%S")
        full_message = f"🏘 *SightWatch — Society Alert*\n\n{message}\n\n_Time: {timestamp}_"

        if self.client is None:
            # Demo mode: print to console
            print(f"[AlertManager DEMO] Would send WhatsApp:\n{full_message}")
            self._mark_sent(key)
            return True

        try:
            msg_kwargs = {
                "from_": self.from_number,
                "to": self._format_to(),
                "body": full_message
            }

            # Attach snapshot if provided
            # Note: Twilio requires publicly accessible URL for media.
            # For production, upload frame to a public URL or use Twilio's media hosting.
            # For now, we send text-only with a note.
            if frame_rgb is not None:
                msg_kwargs["body"] += "\n\n_(Snapshot captured — upgrade to production hosting to attach images)_"

            self.client.messages.create(**msg_kwargs)
            self._mark_sent(key)
            print(f"[AlertManager] WhatsApp sent: {message}")
            return True

        except Exception as e:
            print(f"[AlertManager] Send failed: {e}")
            return False

    def send_unknown_alert(self, sighting_count: int, frame_rgb: np.ndarray = None) -> bool:
        if sighting_count == 1:
            msg = "⚠️ *Unknown person detected* at society entrance.\nThis individual is not in the resident database."
        elif sighting_count < 3:
            msg = f"⚠️ *Unknown person seen again* (sighting #{sighting_count}) at society entrance."
        else:
            msg = f"🚨 *REPEATED UNKNOWN — Sighting #{sighting_count}*\nUnregistered individual seen multiple times. Please verify."

        return self.send_whatsapp(msg, frame_rgb, key="unknown_person")

    def send_known_alert(self, name: str, flat: str = "") -> bool:
        msg = f"✅ *Resident detected*: {name}" + (f" ({flat})" if flat else "")
        return self.send_whatsapp(msg, key=f"known_{name}")

    def send_barcode_alert(self, barcode_value: str) -> bool:
        msg = f"📦 *Barcode scanned*: `{barcode_value}`"
        return self.send_whatsapp(msg, key=f"barcode_{barcode_value}")
