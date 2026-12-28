from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class STTEventType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    STT_EVENT_UNSPECIFIED: _ClassVar[STTEventType]
    START_UTTERANCE: _ClassVar[STTEventType]
    AUDIO: _ClassVar[STTEventType]
    END_UTTERANCE: _ClassVar[STTEventType]
    CANCEL_UTTERANCE: _ClassVar[STTEventType]

class TranscriptEventType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TRANSCRIPT_EVENT_UNSPECIFIED: _ClassVar[TranscriptEventType]
    UTTERANCE_STARTED: _ClassVar[TranscriptEventType]
    PARTIAL_TRANSCRIPT: _ClassVar[TranscriptEventType]
    FINAL_TRANSCRIPT: _ClassVar[TranscriptEventType]
    UTTERANCE_CANCELLED: _ClassVar[TranscriptEventType]
    TRANSCRIPTION_ERROR: _ClassVar[TranscriptEventType]
STT_EVENT_UNSPECIFIED: STTEventType
START_UTTERANCE: STTEventType
AUDIO: STTEventType
END_UTTERANCE: STTEventType
CANCEL_UTTERANCE: STTEventType
TRANSCRIPT_EVENT_UNSPECIFIED: TranscriptEventType
UTTERANCE_STARTED: TranscriptEventType
PARTIAL_TRANSCRIPT: TranscriptEventType
FINAL_TRANSCRIPT: TranscriptEventType
UTTERANCE_CANCELLED: TranscriptEventType
TRANSCRIPTION_ERROR: TranscriptEventType

class TranscriptionContext(_message.Message):
    __slots__ = ("business_name", "domain_description", "vocabulary")
    BUSINESS_NAME_FIELD_NUMBER: _ClassVar[int]
    DOMAIN_DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    VOCABULARY_FIELD_NUMBER: _ClassVar[int]
    business_name: str
    domain_description: str
    vocabulary: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, business_name: _Optional[str] = ..., domain_description: _Optional[str] = ..., vocabulary: _Optional[_Iterable[str]] = ...) -> None: ...

class STTRequest(_message.Message):
    __slots__ = ("call_sid", "utterance_id", "event", "audio", "sequence_number", "context", "speech_boundary")
    CALL_SID_FIELD_NUMBER: _ClassVar[int]
    UTTERANCE_ID_FIELD_NUMBER: _ClassVar[int]
    EVENT_FIELD_NUMBER: _ClassVar[int]
    AUDIO_FIELD_NUMBER: _ClassVar[int]
    SEQUENCE_NUMBER_FIELD_NUMBER: _ClassVar[int]
    CONTEXT_FIELD_NUMBER: _ClassVar[int]
    SPEECH_BOUNDARY_FIELD_NUMBER: _ClassVar[int]
    call_sid: str
    utterance_id: str
    event: STTEventType
    audio: bytes
    sequence_number: int
    context: TranscriptionContext
    speech_boundary: SpeechBoundary
    def __init__(self, call_sid: _Optional[str] = ..., utterance_id: _Optional[str] = ..., event: _Optional[_Union[STTEventType, str]] = ..., audio: _Optional[bytes] = ..., sequence_number: _Optional[int] = ..., context: _Optional[_Union[TranscriptionContext, _Mapping]] = ..., speech_boundary: _Optional[_Union[SpeechBoundary, _Mapping]] = ...) -> None: ...

class TranscriptWord(_message.Message):
    __slots__ = ("text", "start", "end", "probability")
    TEXT_FIELD_NUMBER: _ClassVar[int]
    START_FIELD_NUMBER: _ClassVar[int]
    END_FIELD_NUMBER: _ClassVar[int]
    PROBABILITY_FIELD_NUMBER: _ClassVar[int]
    text: str
    start: float
    end: float
    probability: float
    def __init__(self, text: _Optional[str] = ..., start: _Optional[float] = ..., end: _Optional[float] = ..., probability: _Optional[float] = ...) -> None: ...

class STTResponse(_message.Message):
    __slots__ = ("call_sid", "utterance_id", "event", "committed_text", "uncommitted_text", "full_text", "newly_committed_words", "inference_latency_ms", "audio_duration", "error_message")
    CALL_SID_FIELD_NUMBER: _ClassVar[int]
    UTTERANCE_ID_FIELD_NUMBER: _ClassVar[int]
    EVENT_FIELD_NUMBER: _ClassVar[int]
    COMMITTED_TEXT_FIELD_NUMBER: _ClassVar[int]
    UNCOMMITTED_TEXT_FIELD_NUMBER: _ClassVar[int]
    FULL_TEXT_FIELD_NUMBER: _ClassVar[int]
    NEWLY_COMMITTED_WORDS_FIELD_NUMBER: _ClassVar[int]
    INFERENCE_LATENCY_MS_FIELD_NUMBER: _ClassVar[int]
    AUDIO_DURATION_FIELD_NUMBER: _ClassVar[int]
    ERROR_MESSAGE_FIELD_NUMBER: _ClassVar[int]
    call_sid: str
    utterance_id: str
    event: TranscriptEventType
    committed_text: str
    uncommitted_text: str
    full_text: str
    newly_committed_words: _containers.RepeatedCompositeFieldContainer[TranscriptWord]
    inference_latency_ms: float
    audio_duration: float
    error_message: str
    def __init__(self, call_sid: _Optional[str] = ..., utterance_id: _Optional[str] = ..., event: _Optional[_Union[TranscriptEventType, str]] = ..., committed_text: _Optional[str] = ..., uncommitted_text: _Optional[str] = ..., full_text: _Optional[str] = ..., newly_committed_words: _Optional[_Iterable[_Union[TranscriptWord, _Mapping]]] = ..., inference_latency_ms: _Optional[float] = ..., audio_duration: _Optional[float] = ..., error_message: _Optional[str] = ...) -> None: ...

class SpeechBoundary(_message.Message):
    __slots__ = ("last_speech_end_sample", "total_audio_samples")
    LAST_SPEECH_END_SAMPLE_FIELD_NUMBER: _ClassVar[int]
    TOTAL_AUDIO_SAMPLES_FIELD_NUMBER: _ClassVar[int]
    last_speech_end_sample: int
    total_audio_samples: int
    def __init__(self, last_speech_end_sample: _Optional[int] = ..., total_audio_samples: _Optional[int] = ...) -> None: ...
