import { Console } from "node:console";

const output = new Console({
  stdout: process.stdout,
  stderr: process.stderr,
  inspectOptions: { compact: false, breakLength: 1 },
});
const levels = { debug: 10, info: 20, warn: 30, error: 40 };
type Level = keyof typeof levels;
const configuredLevel = process.env.LOG_LEVEL?.toLowerCase() ?? "info";
const threshold = levels[configuredLevel as Level] ?? levels.info;

function log(level: Level, message: unknown, ...details: unknown[]) {
  if (levels[level] < threshold) return;
  output[level](message, ...details);
}

export const logger = {
  debug: (message: unknown, ...details: unknown[]) => log("debug", message, ...details),
  info: (message: unknown, ...details: unknown[]) => log("info", message, ...details),
  warn: (message: unknown, ...details: unknown[]) => log("warn", message, ...details),
  error: (message: unknown, ...details: unknown[]) => log("error", message, ...details),
};
