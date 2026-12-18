import { parsePhoneNumberFromString } from "libphonenumber-js";

export const normalizePhoneNumber = (phoneNumber: unknown): string | null => {
  if (typeof phoneNumber !== "string") {
    return null;
  }

  const parsed = parsePhoneNumberFromString(phoneNumber, {
    defaultCountry: "IN",
    extract: false,
  });

  if (!parsed || !parsed.isValid()) {
    return null;
  }

  return parsed.number;
};
