import stt_pb2

from streaming.session import StreamingSession
from streaming.types import Word


def serialize_word(
    word: Word,
) -> stt_pb2.TranscriptWord:

    response = stt_pb2.TranscriptWord(
        text=word.text,
        start=word.start,
        end=word.end,
    )

    if word.probability is not None:
        response.probability = word.probability

    return response


def build_transcript_response(
    call_sid: str,
    utterance_id: str,
    event: stt_pb2.TranscriptEventType,
    session: StreamingSession,
    newly_committed_words: list[Word],
) -> stt_pb2.STTResponse:

    return stt_pb2.STTResponse(
        call_sid=call_sid,
        utterance_id=utterance_id,
        event=event,
        committed_text=session.committed_text,
        uncommitted_text=session.uncommitted_text,
        full_text=session.full_text,
        newly_committed_words=[
            serialize_word(word)
            for word in newly_committed_words
        ],
        inference_latency_ms=(
            session.last_inference_latency_ms
        ),
        audio_duration=(
            session.last_inference_audio_duration
        ),
    )