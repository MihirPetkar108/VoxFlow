import { WebSocket } from "ws";

import type {
  TwilioIncomingEvent,
  TwilioOutgoingEvent,
} from "../types/twilio.types.ts";

import { createMediaStream } from "../grpc/client.ts";
import { EventType } from "../grpc/types.ts";
import type { MediaStream } from "../grpc/types.ts";

import { mulawToPcm, pcmToMulaw } from "../audio/codec.ts";

export function handleWebSocketConnection(ws: WebSocket) {
  let streamSid: string | null = null;
  let callSid: string | null = null;
  let grpcStream: MediaStream | null = null;
  let stopping = false;

  console.log("New WebSocket connection");

  ws.on("message", (data) => {
    try {
      const message = JSON.parse(data.toString()) as TwilioIncomingEvent;

      if (stopping) return;

      switch (message.event) {
        case "connected": {
          console.log("Protocol connected:", {
            protocol: message.protocol,
            version: message.version,
          });

          break;
        }

        case "start": {
          if (grpcStream) {
            ws.close(1008, "Session already started");
            return;
          }

          streamSid = message.streamSid;
          callSid = message.start.callSid;

          grpcStream = createMediaStream();

          grpcStream.on("data", (frame) => {
            if (
              ws.readyState !== WebSocket.OPEN ||
              stopping ||
              frame.stream_sid !== streamSid ||
              frame.call_sid !== callSid
            ) {
              return;
            }

            if (frame.event === EventType.AUDIO && frame.audio) {
              const mulaw = pcmToMulaw(frame.audio);

              const response: TwilioOutgoingEvent = {
                event: "media",
                streamSid: frame.stream_sid,
                media: {
                  payload: mulaw.toString("base64"),
                },
              };

              ws.send(JSON.stringify(response));
            }

            if (frame.event === EventType.CLEAR) {
              const response: TwilioOutgoingEvent = {
                event: "clear",
                streamSid: frame.stream_sid,
              };

              ws.send(JSON.stringify(response));
            }
          });

          grpcStream.on("error", (error) => {
            if (!stopping) {
              console.error("gRPC stream error:", error);
              ws.close(1011, "Orchestrator error");
            }
          });

          grpcStream.on("end", () => {
            console.log("gRPC stream ended:", {
              callSid,
              streamSid,
            });

            if (ws.readyState === WebSocket.OPEN) {
              ws.close(1000);
            }
          });

          grpcStream.write({
            call_sid: callSid,
            stream_sid: streamSid,
            event: EventType.START,
            sequence_number: message.sequenceNumber,
          });

          console.log("Media session started:", {
            callSid,
            streamSid,
          });

          break;
        }

        case "media": {
          if (
            !grpcStream ||
            !callSid ||
            !streamSid ||
            message.streamSid !== streamSid
          ) {
            console.warn("Invalid media session");
            return;
          }

          const mulaw = Buffer.from(message.media.payload, "base64");

          const pcm = mulawToPcm(mulaw);

          grpcStream.write({
            call_sid: callSid,
            stream_sid: streamSid,
            event: EventType.AUDIO,
            audio: pcm,
            sequence_number: message.sequenceNumber,
            timestamp_ms: String(message.media.timestamp),
          });

          break;
        }

        case "mark": {
          console.log("Playback acknowledgement:", {
            streamSid,
            name: message.mark.name,
          });

          break;
        }

        case "dtmf": {
          console.log("DTMF received:", {
            streamSid,
            digit: message.dtmf.digit,
          });

          break;
        }

        case "stop": {
          stopping = true;

          if (grpcStream && callSid && streamSid) {
            grpcStream.write({
              call_sid: callSid,
              stream_sid: streamSid,
              event: EventType.STOP,
              sequence_number: message.sequenceNumber,
            });

            grpcStream.end();
          }

          console.log("Media session stopped:", {
            callSid,
            streamSid,
          });

          ws.close(1000);

          break;
        }

        default: {
          console.warn("Unknown WebSocket event");
        }
      }
    } catch (error) {
      console.error("Failed to process message:", error);
      ws.close(1011, "Media processing error");
    }
  });

  ws.on("close", () => {
    if (grpcStream && !stopping) {
      stopping = true;
      grpcStream.cancel();
    }

    console.log("WebSocket disconnected:", {
      callSid,
      streamSid,
    });
  });

  ws.on("error", (error) => {
    console.error("WebSocket error:", error);

    if (grpcStream && !stopping) {
      stopping = true;
      grpcStream.cancel();
    }

    ws.terminate();
  });
}
