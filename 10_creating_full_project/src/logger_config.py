# logger_config.py
import logging
from logging import StreamHandler

from core.config import settings
from termcolor import colored


class ColoredFormatter(logging.Formatter):
    COLORS = {
        "DEBUG": "blue",
        "INFO": "green",
        "WARNING": "yellow",
        "ERROR": "red",
        "CRITICAL": "red",
    }

    ATTRS = {
        "DEBUG": [],
        "INFO": [],
        "WARNING": [],
        "ERROR": [],
        "CRITICAL": ["bold"],
    }

    BASE_FMT = "%(levelname)s:\t  %(asctime)s [%(filename)s] - %(message)s"
    LINE_FMT = "%(levelname)s:\t  %(asctime)s [%(filename)s:%(lineno)d] - %(message)s"

    def format(self, record):
        # для warning, error, critical добавляем номер строки
        if record.levelname in ("WARNING", "ERROR", "CRITICAL"):
            self._style._fmt = self.LINE_FMT
        else:
            self._style._fmt = self.BASE_FMT

        msg = super().format(record)
        color = self.COLORS.get(record.levelname, "white")
        attrs = self.ATTRS.get(record.levelname, [])
        return colored(msg, color, attrs=attrs)


def setup_logger(level: int = logging.INFO, log_file: str = "app.log"):
    logger = logging.getLogger("my_app")
    logger.setLevel(level)
    logger.handlers.clear()  # убираем старые хендлеры

    # поток в консоль
    ch = StreamHandler()
    ch.setFormatter(
        ColoredFormatter("%(levelname)s:\t  %(asctime)s [%(filename)s] - %(message)s")
    )
    logger.addHandler(ch)

    # # лог в файл без цветов
    # fh = FileHandler(log_file)
    # fh.setFormatter(
    #     logging.Formatter("%(levelname)s | %(asctime)s | [%(filename)s] | %(message)s")
    # )
    # logger.addHandler(fh)

    return logger

logger = setup_logger(level=settings.LOGGING)
