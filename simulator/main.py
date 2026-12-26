import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logger = logging.getLogger(__name__)

import asyncio
import json
import base64

import sounddevice as sd
import websockets

from audio import (
    SAMPLE_RATE,
    CHANNELS,
    CHUNK_SIZE,
    pcm_to_mulaw,
    mulaw_to_pcm
)

from protocol import TwilioProtocol

# Audio device configuration
sd.default.device = (2, 1)

GATEWAY_URL = "ws://127.0.0.1:4000/media"


async def main():
    protocol = TwilioProtocol()

    loop = asyncio.get_running_loop()
    audio_queue = asyncio.Queue(maxsize=50)

    def enqueue_audio(data):
        if audio_queue.full():
            audio_queue.get_nowait()

        audio_queue.put_nowait(data)

    def microphone_callback(indata, frames, time, status):
        if status:
            logger.warning('Microphone status: %s', status)

        loop.call_soon_threadsafe(
            enqueue_audio,
            bytes(indata)
        )

    async with websockets.connect(GATEWAY_URL) as ws:
        logger.info("Connected to Media Gateway")

        await ws.send(protocol.connected())
        await ws.send(protocol.start())

        logger.info('Call SID: %s', protocol.call_sid)
        logger.info('Stream SID: %s', protocol.stream_sid)

        async def send_audio():
            while True:
                pcm = await audio_queue.get()
                mulaw = pcm_to_mulaw(pcm)

                await ws.send(protocol.media(mulaw))

        async def receive_audio(output_stream):
            async for raw_message in ws:
                message = json.loads(raw_message)

                if message["event"] == "media":
                    mulaw = base64.b64decode(
                        message["media"]["payload"]
                    )

                    pcm = mulaw_to_pcm(mulaw)

                    await asyncio.to_thread(
                        output_stream.write,
                        pcm
                    )

        with sd.RawInputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=CHUNK_SIZE,
            callback=microphone_callback
        ), sd.RawOutputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=CHUNK_SIZE
        ) as output_stream:

            logger.info("Audio streaming started.")
            logger.info("Speak into your microphone.")
            logger.info("Press Ctrl+C to stop.")

            tasks = [
                asyncio.create_task(send_audio()),
                asyncio.create_task(receive_audio(output_stream))
            ]

            try:
                done, pending = await asyncio.wait(
                    tasks,
                    return_when=asyncio.FIRST_COMPLETED
                )

                for task in done:
                    task.result()

            finally:
                for task in tasks:
                    task.cancel()

                await asyncio.gather(
                    *tasks,
                    return_exceptions=True
                )

                try:
                    await ws.send(protocol.stop())
                except websockets.exceptions.ConnectionClosed:
                    pass


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("\nSimulator stopped.")
