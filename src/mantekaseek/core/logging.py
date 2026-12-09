import json
import logging
import sys
from pathlib import Path


class _JSONFormatter(logging.Formatter):
    """Formateador que produce logs en formato JSON estructurado."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj: dict[str, object] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Añadir campos extra si están presentes
        extra_keys = set(record.__dict__.keys()) - {
            "name",
            "msg",
            "args",
            "levelname",
            "levelno",
            "pathname",
            "filename",
            "module",
            "exc_info",
            "exc_text",
            "stack_info",
            "stackLevel",
            "lineno",
            "created",
            "msecs",
            "relativeCreated",
        }
        for key in extra_keys:
            log_obj[key] = record.__dict__[key]
        return json.dumps(log_obj, ensure_ascii=False)


def _default_formatter(
    fmt: str = "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt: str = "%Y-%m-%d %H:%M:%S",
) -> logging.Formatter:
    return logging.Formatter(fmt=fmt, datefmt=datefmt)


def setup_logging(
    log_file: Path,
    name: str = "mantekaseek",
    level: int = logging.INFO,
    structured: bool = False,
) -> logging.Logger:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    formatter = (
        _JSONFormatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        if structured
        else _default_formatter()
    )

    has_file = any(
        isinstance(h, logging.FileHandler) and Path(h.baseFilename) == log_file.resolve()
        for h in logger.handlers
    )
    if not has_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    stream_handlers = [h for h in logger.handlers if type(h) is logging.StreamHandler]
    if not stream_handlers:
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)
    else:
        for sh in stream_handlers:
            if getattr(sh.stream, "closed", False):
                sh.stream = sys.stderr

    return logger
