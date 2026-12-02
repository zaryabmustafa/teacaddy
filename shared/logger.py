import logging
import os

formatter = logging.Formatter(
    '%(asctime)s [%(name)s] %(levelname)-5s %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)


def get_logger(name , log_file):
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        # Console handler
        ch = logging.StreamHandler()
        ch.setFormatter(formatter)
        logger.addHandler(ch)
        # File handler. An unwritable logs/ (a bind mount owned by another user)
        # must not stop the service: fall back to the console, which Docker keeps.
        log_dir = os.path.join(os.path.dirname(__file__),'..', 'logs')
        log_path = os.path.join(log_dir, log_file)
        try:
            os.makedirs(log_dir, exist_ok=True)
            fh = logging.FileHandler(log_path, mode='w')
        except OSError as exc:
            logger.warning(f"Cannot write {log_path} ({exc}); logging to the console only.")
        else:
            fh.setFormatter(formatter)
            logger.addHandler(fh)
    return logger