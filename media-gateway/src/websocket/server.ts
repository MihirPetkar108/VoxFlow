import { logger } from "../utils/logger.ts";
import { WebSocketServer } from "ws";
import { handleWebSocketConnection } from "./handler.ts";

export function createWebSocketServer(port: number): WebSocketServer {
  const wss = new WebSocketServer({
    port,
    host: "127.0.0.1",
    path: "/media",
  });

  wss.on("connection", handleWebSocketConnection);

  wss.on("listening", () => {
    logger.info(`WebSocket server is listening on port ${port}`);
  });

  wss.on("error", (error) => {
    logger.error("WebSocket server error:", error);
  });

  return wss;
}
