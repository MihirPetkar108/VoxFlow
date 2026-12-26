import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logger = logging.getLogger(__name__)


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


import media_pb2_grpc

from clients.stt.client import STTClient
from services.media_service import CallOrchestratorService


HOST = "127.0.0.1"
PORT = 50051


async def main():

    stt_client = STTClient()

    server = grpc.aio.server()

    try:

        await stt_client.connect()

        media_pb2_grpc.add_CallOrchestratorServicer_to_server(
            CallOrchestratorService(
                stt_client=stt_client,
            ),
            server,
        )

        bound_port = server.add_insecure_port(
            f"{HOST}:{PORT}"
        )

        if bound_port == 0:

            raise RuntimeError(
                f"Failed to bind to {HOST}:{PORT}"
            )

        await server.start()

        logger.info(
            "Call Orchestrator running on %s:%s",
            HOST,
            PORT,
        )

        await server.wait_for_termination()

    finally:

        try:

            await server.stop(grace=5)

        finally:

            await stt_client.close()


if __name__ == "__main__":

    try:

        asyncio.run(main())

    except KeyboardInterrupt:

        logger.info(
            "\nCall Orchestrator stopped."
        )