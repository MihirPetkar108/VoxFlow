import { Router } from "express";
import { sendOTP, verifyOTP } from "./auth.controller.ts";

const authRouter = Router();

authRouter.post("/otp/send", sendOTP);
authRouter.post("/otp/verify", verifyOTP);

export default authRouter;
