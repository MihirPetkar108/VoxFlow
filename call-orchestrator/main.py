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

# Make generated protobuf modules importable.
sys.path.insert(
    0,
    str(Path(__file__).resolve().parent / "generated")
)

import media_pb2_grpc

from services.media_service import CallOrchestratorService


HOST = "127.0.0.1"
PORT = 50051


async def main():
    server = grpc.aio.server()

    media_pb2_grpc.add_CallOrchestratorServicer_to_server(
        CallOrchestratorService(),
        server
    )

    server.add_insecure_port(f"{HOST}:{PORT}")

    await server.start()

    logger.info(f"Call Orchestrator running on {HOST}:{PORT}")

    try:
        await server.wait_for_termination()
    finally:
        await server.stop(grace=5)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("\nCall Orchestrator stopped.")
