import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logging.getLogger("numba").setLevel(
    logging.WARNING
)

logging.getLogger("httpx").setLevel(
    logging.WARNING
)

logging.getLogger("httpcore").setLevel(
    logging.WARNING
)

logging.getLogger("huggingface_hub").setLevel(
    logging.WARNING
)

logging.getLogger("streaming.session").setLevel(
    logging.DEBUG
)

logging.getLogger("streaming.agreement").setLevel(
    logging.DEBUG
)

logging.getLogger("streaming.deduplication").setLevel(
    logging.DEBUG
)

logging.getLogger("services.stt_service").setLevel(

    logging.DEBUG

)


import asyncio
import sys

from pathlib import Path

import grpc


sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parent
        / "generated"
    ),
)


import stt_pb2_grpc

from config import HOST, PORT

from inference.scheduler import InferenceScheduler
from services.stt_service import SpeechToTextService


logger = logging.getLogger(__name__)


async def main():

    scheduler = InferenceScheduler()

    server = grpc.aio.server()

    try:

        await scheduler.start()

        stt_pb2_grpc.add_SpeechToTextServicer_to_server(
            SpeechToTextService(
                scheduler=scheduler
            ),
            server,
        )

        bound_port = server.add_insecure_port(
            f"{HOST}:{PORT}"
        )

        if bound_port == 0:

            raise RuntimeError(
                f"Unable to bind STT server to {HOST}:{PORT}"
            )

        await server.start()

        logger.info(
            "\nSTT service running on %s:%s",
            HOST,
            PORT,
        )

        await server.wait_for_termination()

    finally:

        await server.stop(grace=5)

        await scheduler.close()


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        logger.info("\nSTT service stopped.")