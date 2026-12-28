import { logger } from "../../utils/logger.ts";
import { twilioClient } from "../../config/twilio.ts";
import twilio from "twilio";

export async function initiateCallService(phoneNumber: string) {
  const from = process.env.TWILIO_PHONE_NUMBER;
  if (!from) {
    throw new Error("TWILIO_PHONE_NUMBER is not configured.");
  }

  const twiml = new twilio.twiml.VoiceResponse();

  twiml.say(
    "Hello! Welcome to VoxFlow. Your phone number has been successfully verified. Our AI voice assistant will be available shortly. Thank you for trying VoxFlow.",
  );

  twiml.hangup();

  // The restricted trial API accepts Twilio's sample instruction URLs.
  // Enable inline instructions only after upgrading the account.
  const isCustomMode = process.env.TWILIO_VOICE_MODE === "custom";
  const instructions = isCustomMode
    ? {
        twiml: twiml.toString(),
        statusCallback: `${process.env.PUBLIC_BASE_URL}/api/telephony/webhooks/status`,
        statusCallbackMethod: "POST",
        statusCallbackEvent: ["initiated", "ringing", "answered", "completed"],
      }
    : {
        url: "https://webhooks.twilio.com/v1/Voice/Template/voice_text_to_speech",
      };

  const call = await twilioClient.calls.create({
    to: phoneNumber,
    from,
    ...instructions,
  });

  logger.info("Call Status Update:", {
    callSid: call.sid,
    status: call.status,
  });

  return {
    callSid: call.sid,
    status: call.status,
  };
}
