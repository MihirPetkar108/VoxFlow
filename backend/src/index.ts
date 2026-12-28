import { logger } from "./utils/logger.ts";
import "dotenv/config";
import express from "express";
import cors from "cors";
import authRouter from "./modules/auth/auth.routes.ts";
import telephonyRouter from "./modules/telephony/telephony.routes.ts";

const app = express();
app.set("trust proxy", 1);
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());
app.use(express.urlencoded({ extended: false }));

app.use("/api/auth", authRouter);
app.use("/api/telephony", telephonyRouter);

app.get("/", (req, res) => {
  res.send("VoxFlow Backend is running!");
});

app.listen(PORT, () => {
  logger.info(`Server is running on port ${PORT}`);
});
