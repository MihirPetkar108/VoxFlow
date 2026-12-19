import type { Client, ClientDuplexStream } from "@grpc/grpc-js";

export const EventType = {
  EVENT_UNSPECIFIED: 0,
  START: 1,
  AUDIO: 2,
  STOP: 3,
  CLEAR: 4,
};

export type EventType = (typeof EventType)[keyof typeof EventType];

export interface MediaFrame {
  call_sid: string;
  stream_sid: string;
  event: EventType;
  audio?: Buffer;
  sequence_number?: string;
  timestamp_ms?: string;
}

export type MediaStream = ClientDuplexStream<MediaFrame, MediaFrame>;

export interface CallOrchestratorClient extends Client {
  streamAudio(): MediaStream;
}
