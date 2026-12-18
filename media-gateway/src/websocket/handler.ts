import { WebSocket } from "ws";

import type {
  TwilioIncomingEvent,
  TwilioOutgoingEvent,
} from "../types/twilio.types";

export function handleWebSocketMessage(ws: WebSocket) {
  let streamSid: string | null = null;
  let callSid: string | null = null;

  ws.on("message", (data) => {
    try {
      const message = JSON.parse(data.toString()) as TwilioIncomingEvent;

      switch (message.event) {
        case "connected": {
          console.log("Protocol connected:", {
            protocol: message.protocol,
            version: message.version,
          });
          break;
        }

        case "start": {
          streamSid = message.streamSid;
          callSid = message.start.callSid;

          console.log("Media stream started:", {
            streamSid,
            callSid,
            mediaFormat: message.start.mediaFormat,
          });
          break;
        }

        case "media": {
          if (!streamSid || message.streamSid !== streamSid) {
            console.error("Invalid media message received");
            return;
          }

          const audioBuffer = Buffer.from(message.media.payload, "base64");

          // Temporary echo for testing bidirectional audio
          const response: TwilioOutgoingEvent = {
            event: "media",
            streamSid,
            media: {
              payload: audioBuffer.toString("base64"),
            },
          };

          ws.send(JSON.stringify(response));
          break;
        }

        case "mark": {
          console.log("Playback acknowledgement:", {
            streamSid,
            name: message.mark.name,
          });
          break;
        }

        case "stop": {
          console.log("Media stream stopped:", {
            streamSid,
            callSid,
          });

          ws.close(1000, "Call completed successfully");
          break;
        }

        default: {
          console.warn("Unknown WebSocket event");
        }
      }
    } catch (error) {
      console.error("Failed to process message:", error);
    }
  });

  ws.on("close", () => {
    console.log("WebSocket connection closed:", {
      streamSid,
      callSid,
    });
  });

  ws.on("error", (error) => {
    console.error("WebSocket error:", error);
  });
}
