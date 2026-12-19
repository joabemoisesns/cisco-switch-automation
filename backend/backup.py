"""Coleta, armazenamento e listagem de backups de configuração Cisco IOS."""

import os
import re
from datetime import datetime

from backend.connection import SwitchConnectionError, switch_session
from backend.logger import get_logger, get_project_root, log_audit_event
from backend.validators import ValidationError, validate_ipv4


logger = get_logger("backup", "app.log")
SAFE_DEVICE_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


class BackupError(RuntimeError):
    """Erro durante a criação ou consulta de backups."""


def sanitize_device_name(device_name):
    """Garante nome seguro para diretórios de backup."""
    if not isinstance(device_name, str) or not device_name.strip():
        raise ValidationError("Nome do switch é obrigatório.")
    cleaned = device_name.strip().replace(" ", "_")
    if not SAFE_DEVICE_RE.match(cleaned):
        raise ValidationError("Nome de switch inválido para backup: {}".format(cleaned))
    return cleaned


def get_device_backup_dir(device_name):
    """Retorna e cria o diretório de backups do switch."""
    safe_name = sanitize_device_name(device_name)
    backup_dir = os.path.join(get_project_root(), "backups", safe_name)
    os.makedirs(backup_dir, exist_ok=True)
    return backup_dir


def create_backup(
    host,
    username,
    password,
    secret="",
    device_name="SWITCH",
    port=22,
    timeout=20,
    operator="system",
    include_startup=False,
    reason="manual",
):
    """Conecta ao switch via SSH, salva running-config com timestamp e audita."""
    clean_ip = validate_ipv4(host)
    safe_name = sanitize_device_name(device_name)
    backup_dir = get_device_backup_dir(safe_name)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

    running_filename = "{}_running_{}.cfg".format(safe_name, timestamp)
    running_path = os.path.join(backup_dir, running_filename)
    startup_path = None

    try:
        with switch_session(
            host=clean_ip,
            username=username,
            password=password,
            secret=secret,
            device_name=safe_name,
            port=port,
            timeout=timeout,
            operator=operator,
        ) as conn:
            running_cfg = conn.send_command("show running-config")
            if not running_cfg or "Invalid input" in running_cfg:
                raise BackupError("Falha ao obter running-config do switch.")

            with open(running_path, "w", encoding="utf-8") as fh:
                fh.write(running_cfg.strip() + "\n")

            if include_startup:
                startup_cfg = conn.send_command("show startup-config")
                if startup_cfg and "startup-config is not present" not in startup_cfg.lower():
                    startup_filename = "{}_startup_{}.cfg".format(safe_name, timestamp)
                    startup_path = os.path.join(backup_dir, startup_filename)
                    with open(startup_path, "w", encoding="utf-8") as fh:
                        fh.write(startup_cfg.strip() + "\n")

        rel_running = os.path.relpath(running_path, get_project_root())
        rel_startup = (
            os.path.relpath(startup_path, get_project_root()) if startup_path else None
        )

        log_audit_event(
            action="backup_create",
            device_name=safe_name,
            host=clean_ip,
            status="success",
            details={
                "reason": reason,
                "running_file": rel_running,
                "startup_file": rel_startup,
                "size_bytes": os.path.getsize(running_path),
            },
            operator=operator,
            backup_path=rel_running,
        )

        return {
            "status": "success",
            "device_name": safe_name,
            "host": clean_ip,
            "timestamp": timestamp,
            "running_backup": rel_running,
            "startup_backup": rel_startup,
            "size_bytes": os.path.getsize(running_path),
        }
    except (SwitchConnectionError, ValidationError, BackupError) as exc:
        log_audit_event(
            action="backup_create",
            device_name=safe_name,
            host=clean_ip,
            status="error",
            details={"reason": reason, "error": str(exc)},
            operator=operator,
        )
        raise BackupError(str(exc))


def list_backups(device_name=None):
    """Lista arquivos de backup salvos, filtrando por switch se informado."""
    root = get_project_root()
    backups_root = os.path.join(root, "backups")
    if not os.path.isdir(backups_root):
        return []

    targets = []
    if device_name:
        safe_name = sanitize_device_name(device_name)
        targets.append((safe_name, os.path.join(backups_root, safe_name)))
    else:
        for entry in sorted(os.listdir(backups_root)):
            full = os.path.join(backups_root, entry)
            if os.path.isdir(full):
                targets.append((entry, full))

    items = []
    for dev, folder in targets:
        if not os.path.isdir(folder):
            continue
        for fname in sorted(os.listdir(folder), reverse=True):
            if not fname.endswith(".cfg"):
                continue
            fpath = os.path.join(folder, fname)
            stat = os.stat(fpath)
            items.append(
                {
                    "device_name": dev,
                    "filename": fname,
                    "path": os.path.relpath(fpath, root),
                    "size_bytes": stat.st_size,
                    "modified_at": datetime.utcfromtimestamp(stat.st_mtime).isoformat() + "Z",
                }
            )

    return items
