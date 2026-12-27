# Performs speech recognition

import logging

import time

import mlx_whisper

import numpy as np
from config import (
    INITIAL_PROMPT,
    MODEL_ID,
    LANGUAGE,
    INPUT_SAMPLE_RATE,
    WARMUP_AUDIO_DURATION,
)

from streaming.types import Word, TranscriptionResult
from .audio import preprocess_audio


logger = logging.getLogger(__name__)


class WhisperModel:
    def __init__(self):
        self._is_warmed_up = False

    @property
    def is_warmed_up(self) -> bool:
        return self._is_warmed_up

    def warmup(self) -> None:
        if self._is_warmed_up:
            return

        logger.info("\nWarming up Whisper model...")

        start = time.perf_counter()

        sample_count = int(
            INPUT_SAMPLE_RATE * WARMUP_AUDIO_DURATION
        )

        audio = np.zeros(
            sample_count,
            dtype="<i2",
        ).tobytes()

        self.transcribe(audio)

        self._is_warmed_up = True

        elapsed_ms = (
            time.perf_counter() - start
        ) * 1000

        logger.info(
            "Whisper model ready:\n"
            "    model: %s\n"
            "    warmup_duration: %.2f seconds\n"
            "    warmup_latency: %.2f ms",
            MODEL_ID,
            WARMUP_AUDIO_DURATION,
            elapsed_ms,
        )

    def transcribe(
        self,
        audio: bytes,
        buffer_offset: float = 0.0,
        initial_prompt: str | None = None,
    ) -> TranscriptionResult:

        samples = preprocess_audio(audio)

        audio_duration = len(audio) / (INPUT_SAMPLE_RATE * 2)

        start = time.perf_counter()

        result = mlx_whisper.transcribe(
            samples,
            path_or_hf_repo=MODEL_ID,
            language=LANGUAGE,
            temperature=0.0,
            condition_on_previous_text=False,
            initial_prompt=(
                INITIAL_PROMPT
                if initial_prompt is None
                else initial_prompt
            ),
            word_timestamps=True,
            no_speech_threshold=0.6,
            logprob_threshold=-1.0,
            compression_ratio_threshold=2.4,
            verbose=False,
        )

        inference_time_ms = (
            time.perf_counter() - start
        ) * 1000

        words: list[Word] = []

        for segment in result["segments"]:
            for word in segment.get("words", []):
                words.append(
                    Word(
                        text=word["word"],
                        start=buffer_offset + float(word["start"]),
                        end=buffer_offset + float(word["end"]),
                        probability=word.get("probability"),
                    )
                )

        transcription = TranscriptionResult(
            words=words,
            inference_time_ms=inference_time_ms,
            audio_duration=audio_duration,
        )

        logger.info(
            'Transcription completed:\n'
            '    text: %s\n'
            '    words: %s\n'
            '    audio_duration: %s\n'
            '    latency_ms: %s',
            transcription.text,
            len(transcription.words),
            round(audio_duration, 2),
            round(inference_time_ms, 2),
        )

        return transcription
