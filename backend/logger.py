"""Módulo de logging e auditoria sem armazenamento de senhas."""

import json
import logging
import os
import re
from datetime import datetime
from logging.handlers import RotatingFileHandler


SENSITIVE_KEYS = {
    "password",
    "passwd",
    "secret",
    "enable_secret",
    "token",
    "api_key",
    "private_key",
    "passphrase",
}

SENSITIVE_PATTERNS = [
    re.compile(r"(?i)(password|passwd|secret|enable\s+secret|token)\s+\S+"),
]


def _sanitize_value(value, key=None):
    """Redige valores sensíveis recursivamente antes de serializar ou logar."""
    if key and key.lower() in SENSITIVE_KEYS:
        return "***REDACTED***"

    if isinstance(value, dict):
        return {k: _sanitize_value(v, k) for k, v in value.items()}

    if isinstance(value, list):
        return [_sanitize_value(item, key) for item in value]

    if isinstance(value, tuple):
        return tuple(_sanitize_value(item, key) for item in value)

    if isinstance(value, str):
        sanitized = value
        for pattern in SENSITIVE_PATTERNS:
            sanitized = pattern.sub(r"\1 ***REDACTED***", sanitized)
        return sanitized

    return value


def get_project_root():
    """Retorna o diretório raiz do projeto."""
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def get_logger(name="cisco_automation", log_file="app.log"):
    """Configura e retorna um logger rotativo para a aplicação."""
    logger = logging.getLogger("{}.{}".format(name, log_file))
    if logger.handlers:
        return logger

    logs_dir = os.path.join(get_project_root(), "logs")
    os.makedirs(logs_dir, exist_ok=True)
    target_path = os.path.join(logs_dir, log_file)

    logger.setLevel(logging.INFO)
    logger.propagate = False

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        target_path,
        maxBytes=2 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


def log_audit_event(
    action,
    device_name,
    host,
    status,
    details=None,
    operator="system",
    backup_path=None,
):
    """Grava evento de auditoria em JSON Lines sem expor credenciais."""
    audit_logger = get_logger("audit", "audit.log")
    payload = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "operator": operator,
        "action": action,
        "device": device_name,
        "host": host,
        "status": status,
        "backup_path": backup_path,
        "details": _sanitize_value(details or {}),
    }
    audit_logger.info(json.dumps(payload, ensure_ascii=False))
    return payload
