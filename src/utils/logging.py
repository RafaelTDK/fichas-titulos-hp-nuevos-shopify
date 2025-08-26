import os
from loguru import logger


def start_test_logging(log_dir_root: str, test_timestamp: str):
    """Start per-test log files directly under the provided log_dir_root.

    This function will create the directory and add two log sinks:
      - detailed (DEBUG)
      - summary (INFO)
    Returns the sink ids so callers can remove them later.
    """
    test_log_dir = os.path.abspath(log_dir_root)
    os.makedirs(test_log_dir, exist_ok=True)
    detailed = os.path.join(test_log_dir, f"run_{test_timestamp}.log")
    summary = os.path.join(test_log_dir, f"run_{test_timestamp}_summary.log")
    id1 = logger.add(detailed, level="DEBUG", rotation="7 days", encoding="utf-8")
    id2 = logger.add(summary, level="INFO", format="{time:HH:mm:ss} | {level} | {message}", rotation="7 days", encoding="utf-8")
    # Also add a console sink so the same messages appear in the terminal during tests
    id3 = logger.add(lambda msg: print(msg, end=''), level="INFO", format="{time:HH:mm:ss} | {level} | {message}")
    # Reduce verbosity of urllib3/requests logs unless needed; keep ERROR by default
    try:
        import logging as _logging
        _logging.getLogger('urllib3').setLevel(_logging.ERROR)
        _logging.getLogger('requests').setLevel(_logging.ERROR)
    except Exception:
        pass
    logger.info(f"Iniciado logging por test en {test_log_dir}")
    return [id1, id2, id3]


def stop_test_logging(sink_ids):
    for sid in sink_ids:
        try:
            logger.remove(sid)
        except Exception:
            pass
    logger.info("Test logging finalizado.")
    return
