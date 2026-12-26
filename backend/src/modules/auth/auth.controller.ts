import { logger } from "../../utils/logger.ts";
import type { Request, Response } from "express";
import { sendOTPService, verifyOTPService } from "./auth.service.ts";
import { normalizePhoneNumber } from "../../utils/phone.ts";
import { initiateCallService } from "../telephony/telephony.service.ts";

export const sendOTP = async (req: Request, res: Response) => {
  const phoneNumber = normalizePhoneNumber(req.body?.phoneNumber);

  if (!phoneNumber) {
    return res.status(400).json({
      success: false,
      message: "Invalid phone number.",
    });
  }

  try {
    const verification = await sendOTPService(phoneNumber);

    return res.status(200).json({
      success: true,
      message: "OTP verification initiated successfully.",
      verificationId: verification.verificationId,
      status: verification.status,
    });
  } catch (error) {
    const twilioError = error as {
      status?: number;
      code?: number;
    };

    if (twilioError.status === 429) {
      return res.status(429).json({
        success: false,
        message: "Too many OTP requests. Try again later.",
      });
    }

    logger.error("Error sending OTP:", {
      status: twilioError.status,
      code: twilioError.code,
    });

    return res.status(500).json({
      success: false,
      message: "Unable to initiate OTP verification.",
    });
  }
};

export const verifyOTP = async (req: Request, res: Response) => {
  const phoneNumber = normalizePhoneNumber(req.body?.phoneNumber);
  const code = req.body?.code;

  if (!phoneNumber) {
    return res.status(400).json({
      success: false,
      message: "Invalid phone number.",
    });
  }

  if (typeof code !== "string" || !/^\d{6}$/.test(code)) {
    return res.status(400).json({
      success: false,
      message: "A valid 6-digit OTP is required.",
    });
  }

  try {
    const verification = await verifyOTPService(phoneNumber, code);

    if (!verification.verified) {
      return res.status(400).json({
        success: false,
        verified: false,
        message: "Invalid OTP.",
      });
    }

    try {
      const call = await initiateCallService(phoneNumber);

      return res.status(200).json({
        success: true,
        verified: true,
        message: "Phone Number verified. Your call has been requested.",
        call,
      });
    } catch (callError) {
      logger.error("Error initiating call:", callError);
      return res.status(500).json({
        success: false,
        message: "OTP verified, but failed to initiate call.",
      });
    }
  } catch (error) {
    const twilioError = error as {
      status?: number;
      code?: number;
    };

    if (twilioError.status === 404) {
      return res.status(400).json({
        success: false,
        verified: false,
        message: "Verification expired or no longer available.",
      });
    }

    if (twilioError.status === 429) {
      return res.status(429).json({
        success: false,
        verified: false,
        message: "Too many verification attempts.",
      });
    }

    logger.error("Error verifying OTP:", {
      status: twilioError.status,
      code: twilioError.code,
    });

    return res.status(500).json({
      success: false,
      message: "Unable to verify OTP.",
    });
  }
};
