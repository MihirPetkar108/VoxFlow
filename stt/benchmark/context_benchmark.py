import argparse
import json
import logging
import random
import statistics

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from config import (
    INITIAL_PROMPT,
    MODEL_ID,
    INPUT_SAMPLE_RATE,
    MODEL_SAMPLE_RATE,
)

from context.builder import ContextBuilder

from inference.model import WhisperModel

from .dataset import BENCHMARK_CASES

from .metrics import (
    AccuracyMetrics,
    evaluate,
)

from .recorder import (
    RECORDINGS_DIR,
    load_recording,
)


logging.basicConfig(
    level=logging.WARNING,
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


RESULTS_DIR = (
    Path(__file__).resolve().parent
    / "results"
)


MODES = (
    "baseline",
    "default",
    "context_aware",
)


def summarize(
    records: list[dict],
) -> dict:

    summary = {}

    for mode in MODES:

        results = [
            record
            for record in records
            if record["mode"] == mode
        ]

        metrics = [
            AccuracyMetrics(
                **record["accuracy"]
            )
            for record in results
        ]

        word_errors = sum(
            metric.word_errors
            for metric in metrics
        )

        reference_words = sum(
            metric.reference_words
            for metric in metrics
        )

        character_errors = sum(
            metric.character_errors
            for metric in metrics
        )

        reference_characters = sum(
            metric.reference_characters
            for metric in metrics
        )

        expected_terms = sum(
            metric.expected_terms
            for metric in metrics
        )

        recognized_terms = sum(
            metric.recognized_terms
            for metric in metrics
        )

        unexpected_terms = sum(
            metric.unexpected_terms
            for metric in metrics
        )

        latencies = [
            record["inference_latency_ms"]
            for record in results
        ]

        total_audio_duration = sum(
            record["audio_duration"]
            for record in results
        )

        summary[mode] = {
            "samples": len(results),

            "wer": (
                word_errors
                / reference_words
            ),

            "cer": (
                character_errors
                / reference_characters
            ),

            "vocabulary_recall": (
                recognized_terms
                / expected_terms
                if expected_terms
                else None
            ),

            "unexpected_terms": unexpected_terms,

            "mean_latency_ms": (
                statistics.mean(latencies)
            ),

            "median_latency_ms": (
                statistics.median(latencies)
            ),

            "rtf": (
                sum(latencies)
                / 1000
                / total_audio_duration
            ),
        }

    return summary


def format_percentage(
    value: float | None,
) -> str:

    if value is None:
        return "N/A"

    return f"{value * 100:.2f}%"


def print_summary(
    summary: dict,
) -> None:

    print("\n" + "=" * 85)

    print("CONTEXTUAL RECOGNITION BENCHMARK")

    print("=" * 85)

    print(
        f"{'Metric':<25}"
        f"{'Baseline':>18}"
        f"{'Default':>18}"
        f"{'Context-aware':>18}"
    )

    print("-" * 85)

    percentage_metrics = (
        ("WER", "wer"),
        ("CER", "cer"),
        (
            "Vocabulary recall",
            "vocabulary_recall",
        ),
    )

    for label, key in percentage_metrics:

        print(
            f"{label:<25}"
            + "".join(
                f"{format_percentage(summary[mode][key]):>18}"
                for mode in MODES
            )
        )

    print(
        f"{'Unexpected terms':<25}"
        + "".join(
            f"{summary[mode]['unexpected_terms']:>18}"
            for mode in MODES
        )
    )

    numeric_metrics = (
        (
            "Mean latency (ms)",
            "mean_latency_ms",
        ),
        (
            "Median latency (ms)",
            "median_latency_ms",
        ),
        ("RTF", "rtf"),
    )

    for label, key in numeric_metrics:

        print(
            f"{label:<25}"
            + "".join(
                f"{summary[mode][key]:>18.3f}"
                for mode in MODES
            )
        )

    print("=" * 85)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--domain",
        choices=(
            "restaurant",
            "healthcare",
            "banking",
            "technology",
        ),
        default=None,
    )

    args = parser.parse_args()

    cases = [
        case
        for case in BENCHMARK_CASES
        if (
            args.domain is None
            or case.domain == args.domain
        )
    ]

    # Validate the complete dataset before
    # loading the model.
    recordings = {}

    for case in cases:

        path = (
            RECORDINGS_DIR
            / f"{case.case_id}.wav"
        )

        if not path.exists():

            raise FileNotFoundError(
                f"Missing recording: {path}\n"
                "Run benchmark.recorder first."
            )

        audio = load_recording(path)

        if not audio:

            raise ValueError(
                f"Empty recording: {path}"
            )

        recordings[case.case_id] = audio

    model = WhisperModel()

    context_builder = ContextBuilder()

    records = []

    rng = random.Random(42)

    print(f"Model: {MODEL_ID}")

    print(f"Benchmark cases: {len(cases)}")

    print(
        f"Total inferences: "
        f"{len(cases) * len(MODES)}"
    )

    print("\nWarming up model...")

    model.warmup()

    for index, case in enumerate(
        cases,
        start=1,
    ):

        audio = recordings[case.case_id]

        context_prompt = context_builder.build(
            context=case.context,
            committed_words=[],
            audio_offset=0.0,
        )

        prompts = {
            "baseline": "",
            "default": None,
            "context_aware": context_prompt,
        }

        print("\n" + "=" * 85)

        print(
            f"Case {index}/{len(cases)}: "
            f"{case.case_id}"
        )

        print(
            f"Reference: {case.reference}"
        )

        # Avoid always running one configuration
        # first or last.
        execution_order = list(MODES)

        rng.shuffle(execution_order)

        for mode in execution_order:

            result = model.transcribe(
                audio=audio,
                initial_prompt=prompts[mode],
            )

            accuracy = evaluate(
                reference=case.reference,
                hypothesis=result.text,
                vocabulary=case.context.vocabulary,
            )

            rtf = (
                result.inference_time_ms
                / 1000
                / result.audio_duration
            )

            record = {
                "case_id": case.case_id,
                "domain": case.domain,
                "mode": mode,
                "reference": case.reference,
                "transcription": result.text,
                "initial_prompt": (
                    INITIAL_PROMPT
                    if prompts[mode] is None
                    else prompts[mode]
                ),
                "accuracy": asdict(accuracy),
                "wer": accuracy.wer,
                "cer": accuracy.cer,
                "vocabulary_recall": (
                    accuracy.vocabulary_recall
                ),
                "inference_latency_ms": (
                    result.inference_time_ms
                ),
                "audio_duration": (
                    result.audio_duration
                ),
                "rtf": rtf,
            }

            records.append(record)

            print(f"\n[{mode.upper()}]")

            print(
                f"Transcript: {result.text}"
            )

            print(
                f"WER: {accuracy.wer * 100:.2f}%"
            )

            print(
                f"CER: {accuracy.cer * 100:.2f}%"
            )

            print(
                "Vocabulary recall: "
                + format_percentage(
                    accuracy.vocabulary_recall
                )
            )

            print(
                f"Unexpected terms: "
                f"{accuracy.unexpected_terms}"
            )

            print(
                f"Latency: "
                f"{result.inference_time_ms:.2f} ms"
            )

            print(f"RTF: {rtf:.3f}")

    summary = summarize(records)

    print_summary(summary)

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    output_path = (
        RESULTS_DIR
        / f"context_benchmark_{timestamp}.json"
    )

    report = {
        "model": MODEL_ID,
        "input_sample_rate": INPUT_SAMPLE_RATE,
        "model_sample_rate": MODEL_SAMPLE_RATE,
        "timestamp": timestamp,
        "domain": args.domain,
        "summary": summary,
        "records": records,
    }

    output_path.write_text(
        json.dumps(
            report,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        f"\nResults saved to: {output_path}"
    )


if __name__ == "__main__":

    main()