import * as grpc from "@grpc/grpc-js";
import * as protoLoader from "@grpc/proto-loader";
import { fileURLToPath } from "node:url";

import type { CallOrchestratorClient, MediaStream } from "./types.ts";

const PROTO_PATH = fileURLToPath(
  new URL("../../../proto/media.proto", import.meta.url),
);

const packageDefinition = protoLoader.loadSync(PROTO_PATH, {
  keepCase: true,
  longs: String,
  enums: Number,
  defaults: true,
  oneofs: true,
});

const proto = grpc.loadPackageDefinition(packageDefinition) as unknown as {
  voxflow: {
    media: {
      CallOrchestrator: new (
        address: string,
        credentials: grpc.ChannelCredentials,
      ) => CallOrchestratorClient;
    };
  };
};

const address = process.env.CALL_ORCHESTRATOR_ADDRESS || "127.0.0.1:50051";

const client = new proto.voxflow.media.CallOrchestrator(
  address,
  grpc.credentials.createInsecure(),
);

export function createMediaStream(): MediaStream {
  return client.streamAudio();
}
