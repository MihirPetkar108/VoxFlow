const BIAS = 0x84;
const CLIP = 32635;

export function mulawToPcm(mulaw: Buffer): Buffer {
  const pcm = Buffer.alloc(mulaw.length * 2);

  for (let i = 0; i < mulaw.length; i++) {
    const sample = ~mulaw[i]! & 0xff;

    const sign = sample & 0x80;
    const exponent = (sample >> 4) & 0x07;
    const mantissa = sample & 0x0f;

    let magnitude = ((mantissa << 3) + BIAS) << exponent;
    magnitude -= BIAS;

    const decoded = sign ? -magnitude : magnitude;

    pcm.writeInt16LE(decoded, i * 2);
  }

  return pcm;
}

export function pcmToMulaw(pcm: Buffer): Buffer {
  if (pcm.length % 2 !== 0) {
    throw new Error("Invalid PCM buffer length");
  }

  const mulaw = Buffer.alloc(pcm.length / 2);

  for (let i = 0; i < pcm.length; i += 2) {
    const sample = pcm.readInt16LE(i);

    const sign = sample < 0 ? 0x80 : 0;

    const magnitude = Math.min(Math.abs(sample), CLIP) + BIAS;

    const exponent = Math.max(
      0,
      Math.min(7, Math.floor(Math.log2(magnitude)) - 7),
    );

    const mantissa = (magnitude >> (exponent + 3)) & 0x0f;

    mulaw[i / 2] = ~(sign | (exponent << 4) | mantissa) & 0xff;
  }

  return mulaw;
}
