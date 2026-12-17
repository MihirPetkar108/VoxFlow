import { verifyService } from "../../config/twilio.ts";

export const sendOTPService = async (phoneNumber: string) => {
  const verification = await verifyService.verifications.create({
    to: phoneNumber,
    channel: "sms",
  });

  return {
    verificationId: verification.sid,
    status: verification.status,
  };
};

export const verifyOTPService = async (phoneNumber: string, code: string) => {
  const verificationCheck = await verifyService.verificationChecks.create({
    to: phoneNumber,
    code,
  });

  return {
    verified: verificationCheck.status === "approved",
    status: verificationCheck.status,
  };
};
