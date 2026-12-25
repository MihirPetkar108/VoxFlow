import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logger = logging.getLogger(__name__)

from config import INPUT_SAMPLE_RATE
from streaming.buffer import AudioBuffer


def generate_audio(duration: float) -> bytes:
    samples = int(duration * INPUT_SAMPLE_RATE)

    return b"\x00\x00" * samples


def print_buffer(buffer: AudioBuffer) -> None:
    logger.info(
        'Buffer state:\n'
        '    start_sample: %s\n'
        '    end_sample: %s\n'
        '    sample_count: %s\n'
        '    offset: %s\n'
        '    duration: %s\n'
        '    end_time: %s',
        buffer.start_sample,
        buffer.end_sample,
        buffer.sample_count,
        buffer.offset,
        buffer.duration,
        buffer.end_time,
    )


def test_buffer():
    buffer = AudioBuffer()

    logger.info("\n1. Append 3 seconds of audio")

    buffer.append(generate_audio(3))

    print_buffer(buffer)

    assert buffer.duration == 3.0
    assert buffer.offset == 0.0
    assert buffer.end_time == 3.0

    logger.info("\n2. Append another 3 seconds")

    buffer.append(generate_audio(3))

    print_buffer(buffer)

    assert buffer.duration == 6.0
    assert buffer.end_time == 6.0

    logger.info("\n3. Create inference snapshot")

    snapshot = buffer.snapshot()

    assert snapshot.duration == 6.0
    assert snapshot.offset == 0.0

    logger.info("\n4. Trim committed audio ending at 4s")

    removed = buffer.trim_committed(4.0)

    logger.info('Removed duration: %s', removed)

    print_buffer(buffer)

    assert removed == 3.0
    assert buffer.offset == 3.0
    assert buffer.duration == 3.0
    assert buffer.end_time == 6.0

    logger.info("\n5. Verify snapshot remains unchanged")

    assert snapshot.duration == 6.0
    assert snapshot.offset == 0.0
    assert snapshot.end_time == 6.0

    logger.info("\n6. Append another 2 seconds")

    buffer.append(generate_audio(2))

    print_buffer(buffer)

    assert buffer.offset == 3.0
    assert buffer.duration == 5.0
    assert buffer.end_time == 8.0

    logger.info("\n7. Trim again after committing until 6s")

    buffer.trim_committed(6.0)

    print_buffer(buffer)

    assert buffer.offset == 5.0
    assert buffer.duration == 3.0
    assert buffer.end_time == 8.0

    logger.info("\n8. Check maximum duration")

    buffer.append(generate_audio(30))

    assert buffer.is_over_limit

    logger.info("\n9. Reset buffer")

    buffer.reset()

    assert buffer.is_empty
    assert buffer.duration == 0.0
    assert buffer.offset == 0.0

    logger.info("\nAll audio buffer tests passed!")


if __name__ == "__main__":
    test_buffer()
