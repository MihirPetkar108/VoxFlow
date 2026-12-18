import "dotenv/config";
import twilio from "twilio";

const ACCOUNT_SID = process.env.TWILIO_ACCOUNT_SID;
const AUTH_TOKEN = process.env.TWILIO_AUTH_TOKEN;
const VERIFY_SERVICE_SID = process.env.TWILIO_VERIFY_SERVICE_SID;

if (!ACCOUNT_SID || !AUTH_TOKEN || !VERIFY_SERVICE_SID) {
  throw new Error(
    "Twilio credentials are not set in the environment variables.",
  );
}

export const twilioClient = twilio(ACCOUNT_SID, AUTH_TOKEN);

export const verifyService =
  twilioClient.verify.v2.services(VERIFY_SERVICE_SID);
