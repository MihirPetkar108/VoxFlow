import "dotenv/config";
import { createWebSocketServer } from "./websocket/server.ts";

const PORT = Number(process.env.MEDIA_GATEWAY_PORT || 4000);

createWebSocketServer(PORT);
