export interface ConnectedEvent {
  event: "connected";
  protocol: string;
  version: string;
}

export interface StartEvent {
  event: "start";
  sequenceNumber: string;
  streamSid: string;

  start: {
    accountSid: string;
    callSid: string;
    tracks: string[];

    mediaFormat: {
      encoding: string;
      sampleRate: number;
      channels: number;
    };

    customParameters: Record<string, string>;
  };
}

export interface MediaEvent {
  event: "media";
  sequenceNumber: string;
  streamSid: string;

  media: {
    track: string;
    chunk: string;
    timestamp: number;
    payload: string;
  };
}

export interface MarkEvent {
  event: "mark";
  sequenceNumber: string;
  streamSid: string;

  mark: {
    name: string;
  };
}

export interface DtmfEvent {
  event: "dtmf";
  sequenceNumber: string;
  streamSid: string;

  dtmf: {
    track: string;
    digit: string;
  };
}

export interface StopEvent {
  event: "stop";
  sequenceNumber: string;
  streamSid: string;

  stop: {
    accountSid: string;
    callSid: string;
  };
}

export type TwilioIncomingEvent =
  | ConnectedEvent
  | StartEvent
  | MediaEvent
  | MarkEvent
  | DtmfEvent
  | StopEvent;

export type TwilioOutgoingEvent =
  | {
      event: "media";
      streamSid: string;
      media: {
        payload: string;
      };
    }
  | {
      event: "mark";
      streamSid: string;
      mark: {
        name: string;
      };
    }
  | {
      event: "clear";
      streamSid: string;
    };
