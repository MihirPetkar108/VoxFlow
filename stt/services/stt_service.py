# Manages transcription sessions

import asyncio
import logging

from uuid import uuid4

import grpc

import stt_pb2
import stt_pb2_grpc

from inference.scheduler import InferenceScheduler
from streaming.session import StreamingSession
from streaming.finalization import SpeechBoundary

from context.types import TranscriptionContext

from .response import build_transcript_response


logger = logging.getLogger(__name__)


class SpeechToTextService(
    stt_pb2_grpc.SpeechToTextServicer
):

    def __init__(
        self,
        scheduler: InferenceScheduler,
    ):

        self.scheduler = scheduler

    async def StreamTranscription(
        self,
        request_iterator,
        context,
    ):

        stream_id = uuid4().hex

        call_sid: str | None = None
        utterance_id: str | None = None

        session: StreamingSession | None = None

        inference_task: asyncio.Task | None = None

        last_sequence_number = 0
        published_committed_count = 0

        response_queue: asyncio.Queue[
            stt_pb2.STTResponse | None
        ] = asyncio.Queue()

        logger.info(
            "STT stream opened: %s",
            stream_id,
        )

        async def run_incremental_inference(
            current_session: StreamingSession,
            current_call_sid: str,
            current_utterance_id: str,
        ):

            nonlocal published_committed_count

            while current_session.should_transcribe():

                previous_text = (
                    current_session.full_text
                )

                newly_committed = (
                    await current_session.transcribe()
                )

                # The utterance may have been cancelled.
                if session is not current_session:
                    return

                text_changed = (
                    current_session.full_text
                    != previous_text
                )

                if text_changed or newly_committed:

                    response = build_transcript_response(
                        call_sid=current_call_sid,
                        utterance_id=current_utterance_id,
                        event=stt_pb2.PARTIAL_TRANSCRIPT,
                        session=current_session,
                        newly_committed_words=(
                            newly_committed
                        ),
                    )

                    await response_queue.put(
                        response
                    )

                    published_committed_count = len(
                        current_session.state.committed_words
                    )

        async def wait_for_inference():

            nonlocal inference_task

            if inference_task is not None:

                task = inference_task

                inference_task = None

                await task

        async def schedule_inference():

            nonlocal inference_task

            if (
                inference_task is not None
                and inference_task.done()
            ):

                await wait_for_inference()

            if (
                session is not None
                and call_sid is not None
                and utterance_id is not None
                and inference_task is None
                and session.should_transcribe()
            ):

                inference_task = asyncio.create_task(
                    run_incremental_inference(
                        session,
                        call_sid,
                        utterance_id,
                    )
                )

        async def consume_requests():

            nonlocal call_sid
            nonlocal utterance_id
            nonlocal session
            nonlocal last_sequence_number
            nonlocal published_committed_count

            try:

                async for request in request_iterator:

                    if (
                        not request.call_sid
                        or not request.utterance_id
                    ):

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Missing session identifiers",
                        )

                    if call_sid is None:

                        call_sid = request.call_sid

                    elif request.call_sid != call_sid:

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Call identifier mismatch",
                        )

                    if len(request.audio) % 2 != 0:

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Invalid PCM16 audio length",
                        )

                    # Context is only accepted when
                    # starting a new utterance.
                    if (
                        request.HasField("context")
                        and request.event
                        != stt_pb2.START_UTTERANCE
                    ):

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Transcription context is only allowed "
                            "in START_UTTERANCE",
                        )

                    if (
                        request.HasField("speech_boundary")
                        and request.event != stt_pb2.END_UTTERANCE
                    ):

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Speech boundary is only allowed "
                            "in END_UTTERANCE",
                        )

                    if request.event == (
                        stt_pb2.START_UTTERANCE
                    ):

                        if session is not None:

                            await context.abort(
                                grpc.StatusCode.FAILED_PRECONDITION,
                                "An utterance is already active",
                            )

                        if request.sequence_number != 1:

                            await context.abort(
                                grpc.StatusCode.INVALID_ARGUMENT,
                                "First sequence number must be 1",
                            )

                        utterance_id = (
                            request.utterance_id
                        )

                        last_sequence_number = 1
                        published_committed_count = 0

                        # Convert protobuf context into
                        # our internal immutable dataclass.
                        transcription_context = (
                            TranscriptionContext(
                                business_name=(
                                    request.context.business_name
                                ),
                                domain_description=(
                                    request.context.domain_description
                                ),
                                vocabulary=tuple(
                                    request.context.vocabulary
                                ),
                            )
                            if request.HasField("context")
                            else TranscriptionContext()
                        )

                        session = StreamingSession(
                            session_id=(
                                f"{stream_id}:"
                                f"{utterance_id}:"
                                f"{uuid4().hex}"
                            ),
                            scheduler=self.scheduler,
                            context=transcription_context,
                        )

                        logger.debug(
                            "Transcription context initialized:\n"
                            "    call_sid: %s\n"
                            "    utterance_id: %s\n"
                            "    context_provided: %s\n"
                            "    vocabulary_count: %s",
                            call_sid,
                            utterance_id,
                            request.HasField("context"),
                            len(
                                transcription_context.vocabulary
                            ),
                        )

                        if request.audio:

                            session.append_audio(
                                request.audio
                            )

                        await response_queue.put(
                            stt_pb2.STTResponse(
                                call_sid=call_sid,
                                utterance_id=utterance_id,
                                event=(
                                    stt_pb2.UTTERANCE_STARTED
                                ),
                            )
                        )

                        logger.info(
                            "STT utterance started:\n"
                            "    call_sid: %s\n"
                            "    utterance_id: %s",
                            call_sid,
                            utterance_id,
                        )

                        await schedule_inference()

                        continue

                    if (
                        call_sid is None
                        or session is None
                        or utterance_id is None
                    ):

                        await context.abort(
                            grpc.StatusCode.FAILED_PRECONDITION,
                            "No active utterance",
                        )

                        return

                    if (
                        request.utterance_id
                        != utterance_id
                    ):

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Utterance identifier mismatch",
                        )

                    if request.sequence_number != (
                        last_sequence_number + 1
                    ):

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Invalid sequence number",
                        )

                    last_sequence_number = (
                        request.sequence_number
                    )

                    if request.event == stt_pb2.AUDIO:

                        if not request.audio:

                            await context.abort(
                                grpc.StatusCode.INVALID_ARGUMENT,
                                "Empty audio frame",
                            )

                        session.append_audio(
                            request.audio
                        )

                        await schedule_inference()

                    elif request.event == (
                        stt_pb2.END_UTTERANCE
                    ):

                        if request.audio:

                            await context.abort(
                                grpc.StatusCode.INVALID_ARGUMENT,
                                "END_UTTERANCE must not contain audio",
                            )

                        current_session = session

                        speech_boundary = (
                            SpeechBoundary(
                                last_speech_end_sample=(
                                    request.speech_boundary
                                    .last_speech_end_sample
                                ),
                                total_audio_samples=(
                                    request.speech_boundary
                                    .total_audio_samples
                                ),
                            )
                            if request.HasField("speech_boundary")
                            else None
                        )

                        final_text = (
                            await current_session.finalize(
                                speech_boundary=speech_boundary,
                            )
                        )

                        await wait_for_inference()

                        # Include only committed words that
                        # have not already been published.
                        newly_committed = (
                            current_session.state
                            .committed_words[
                                published_committed_count:
                            ]
                        )

                        response = build_transcript_response(
                            call_sid=call_sid,
                            utterance_id=utterance_id,
                            event=stt_pb2.FINAL_TRANSCRIPT,
                            session=current_session,
                            newly_committed_words=(
                                newly_committed
                            ),
                        )

                        await response_queue.put(
                            response
                        )

                        logger.info(
                            "STT utterance finalized:\n"
                            "    call_sid: %s\n"
                            "    utterance_id: %s\n"
                            "    transcript: %s",
                            call_sid,
                            utterance_id,
                            final_text,
                        )

                        session = None
                        utterance_id = None
                        last_sequence_number = 0
                        published_committed_count = 0

                    elif request.event == (
                        stt_pb2.CANCEL_UTTERANCE
                    ):

                        if request.audio:

                            await context.abort(
                                grpc.StatusCode.INVALID_ARGUMENT,
                                "CANCEL_UTTERANCE must not contain audio",
                            )

                        cancelled_id = utterance_id

                        # Prevent outstanding inference from
                        # publishing further partial responses.
                        session = None
                        utterance_id = None
                        last_sequence_number = 0
                        published_committed_count = 0

                        await wait_for_inference()

                        await response_queue.put(
                            stt_pb2.STTResponse(
                                call_sid=call_sid,
                                utterance_id=cancelled_id,
                                event=(
                                    stt_pb2.UTTERANCE_CANCELLED
                                ),
                            )
                        )

                        logger.info(
                            "STT utterance cancelled: %s",
                            cancelled_id,
                        )

                    else:

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Unsupported STT event",
                        )

            finally:

                # Discard unfinished utterances when the
                # client closes its request stream.
                session = None

                try:

                    await wait_for_inference()

                finally:

                    await response_queue.put(None)

        consumer_task = asyncio.create_task(
            consume_requests()
        )

        try:

            while True:

                response = await response_queue.get()

                if response is None:

                    break

                yield response

            await consumer_task

        finally:

            if not consumer_task.done():

                consumer_task.cancel()

            await asyncio.gather(
                consumer_task,
                return_exceptions=True,
            )

            logger.info(
                "STT stream closed: %s",
                stream_id,
            )