import { logger } from "../../utils/logger.ts";
import type { Request, Response } from "express";

export function handleCallStatus(req: Request, res: Response) {
  const { CallSid, CallStatus, CallDuration } = req.body;

  logger.info("Call Status Update:", {
    CallSid,
    CallStatus,
    CallDuration,
  });

  res.sendStatus(200);
}
