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
        # File handler
        log_dir = os.path.join(os.path.dirname(__file__),'..', 'logs')
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, log_file)
        fh = logging.FileHandler(log_path, mode='w')
        fh.setFormatter(formatter)
        logger.addHandler(fh)
    return logger