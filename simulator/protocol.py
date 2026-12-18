import json
import base64
import uuid


class TwilioProtocol:
    def __init__(self):
        self.account_sid = "AC" + uuid.uuid4().hex
        self.call_sid = "CA" + uuid.uuid4().hex
        self.stream_sid = "MZ" + uuid.uuid4().hex

        self.sequence_number = 0
        self.chunk = 0
        self.timestamp = 0

    def next_sequence(self):
        self.sequence_number += 1
        return str(self.sequence_number)

    def connected(self):
        return json.dumps({
            "event": "connected",
            "protocol": "Call",
            "version": "1.0.0"
        })

    def start(self):
        return json.dumps({
            "event": "start",
            "sequenceNumber": self.next_sequence(),
            "streamSid": self.stream_sid,
            "start": {
                "accountSid": self.account_sid,
                "streamSid": self.stream_sid,
                "callSid": self.call_sid,
                "tracks": ["inbound"],
                "mediaFormat": {
                    "encoding": "audio/x-mulaw",
                    "sampleRate": 8000,
                    "channels": 1
                },
                "customParameters": {}
            }
        })

    def media(self, audio: bytes):
        self.chunk += 1

        message = {
            "event": "media",
            "sequenceNumber": self.next_sequence(),
            "streamSid": self.stream_sid,
            "media": {
                "track": "inbound",
                "chunk": str(self.chunk),
                "timestamp": str(self.timestamp),
                "payload": base64.b64encode(audio).decode("ascii")
            }
        }

        self.timestamp += len(audio) * 1000 // 8000

        return json.dumps(message)

    def stop(self):
        return json.dumps({
            "event": "stop",
            "sequenceNumber": self.next_sequence(),
            "streamSid": self.stream_sid,
            "stop": {
                "accountSid": self.account_sid,
                "callSid": self.call_sid
            }
        })