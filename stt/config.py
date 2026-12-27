HOST = "127.0.0.1"
PORT = 50052

INPUT_SAMPLE_RATE = 8000
MODEL_SAMPLE_RATE = 16000

MODEL_ID = "mlx-community/whisper-large-v3-turbo"
LANGUAGE = "en"

INITIAL_PROMPT = (
    "VoxFlow is a real-time AI voice assistant platform."
)

# Model warmup
WARMUP_AUDIO_DURATION = 2.0

# Streaming STT configuration
MIN_AUDIO_DURATION = 1.5
TRANSCRIPTION_INTERVAL = 1.5

MAX_BUFFER_DURATION = 30.0
AUDIO_OVERLAP_DURATION = 1.0

# SLIDING WINDOW + LOCAL AGREEMENT ALGORITHM

# LocalAgreement - 2
AGREEMENT_COUNT = 2

# Commitment safety
COMMIT_SAFETY_MARGIN = 0.5

# Timestamp-aware deduplication
# Timestamp-aware deduplication
DEDUP_TIMESTAMP_TOLERANCE = 0.2
DEDUP_MAX_MATCH_WORDS = 10
DEDUP_MIN_OVERLAP_RATIO = 0.5

# Inference worker pool
INFERENCE_WORKER_COUNT = 1

# Sentence-aware buffer trimming
FALLBACK_TRIM_DURATION = 15.0
SENTENCE_ENDINGS = (".", "?", "!")

MAX_BUFFER_DURATION = 30.0
AUDIO_OVERLAP_DURATION = 1.0

# Dynamic contextual prompting
MAX_CONTEXT_VOCABULARY = 30
MAX_CONTEXT_HISTORY_WORDS = 30
MAX_CONTEXT_PROMPT_CHARS = 800