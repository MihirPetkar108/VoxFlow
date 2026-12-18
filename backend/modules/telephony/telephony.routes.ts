import { Router } from "express";
import twilio from "twilio";
import { handleCallStatus } from "./telephony.controller.ts";

const telephonyRouter = Router();

telephonyRouter.post("/webhooks/status", twilio.webhook(), handleCallStatus);

export default telephonyRouter;
