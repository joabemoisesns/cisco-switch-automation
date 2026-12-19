"""Restauração de configurações Cisco IOS a partir de backups salvos."""

import os

from backend.backup import BackupError, create_backup, sanitize_device_name
from backend.connection import SwitchConnectionError, switch_session
from backend.logger import get_logger, get_project_root, log_audit_event
from backend.validators import (
    ValidationError,
    validate_confirmation_token,
    validate_ipv4,
)


logger = get_logger("restore", "app.log")


class RestoreError(RuntimeError):
    """Erro durante a restauração de configuração no switch."""


def resolve_backup_file(backup_path):
    """Resolve e valida um caminho de backup dentro de backups/."""
    if not backup_path or not isinstance(backup_path, str):
        raise ValidationError("Caminho de backup é obrigatório.")

    root = os.path.abspath(get_project_root())
    backups_root = os.path.abspath(os.path.join(root, "backups"))
    candidate = backup_path.strip()

    if not os.path.isabs(candidate):
        candidate = os.path.abspath(os.path.join(root, candidate))
    else:
        candidate = os.path.abspath(candidate)

    if os.path.commonpath([backups_root, candidate]) != backups_root:
        raise ValidationError("Caminho de backup fora do diretório permitido.")

    if not os.path.isfile(candidate) or not candidate.endswith(".cfg"):
        raise ValidationError("Arquivo de backup não encontrado ou inválido: {}".format(backup_path))

    return candidate


def extract_config_commands(config_text):
    """Filtra linhas aplicáveis de um running-config Cisco IOS para restauração."""
    ignored_prefixes = (
        "!",
        "Building configuration",
        "Current configuration",
        "version ",
        "service timestamps",
        "no service pad",
        "ntp clock-period",
        "end",
    )
    commands = []
    for raw_line in config_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if any(line.startswith(prefix) for prefix in ignored_prefixes):
            continue
        commands.append(line)
    return commands


def restore_backup(
    host,
    username,
    password,
    backup_path,
    secret="",
    device_name="SWITCH",
    port=22,
    timeout=30,
    operator="system",
    dry_run=False,
    backup_before=True,
    save_memory=False,
    confirmation_token=None,
    expected_token=None,
):
    """Restaura um arquivo de backup no switch via SSH com auditoria."""
    clean_ip = validate_ipv4(host)
    safe_name = sanitize_device_name(device_name)
    resolved_path = resolve_backup_file(backup_path)
    rel_backup = os.path.relpath(resolved_path, get_project_root())

    with open(resolved_path, "r", encoding="utf-8") as fh:
        content = fh.read()

    commands = extract_config_commands(content)
    if not commands:
        raise RestoreError("Arquivo de backup não contém comandos aplicáveis.")

    if not dry_run:
        validate_confirmation_token(confirmation_token, expected_token)

    if dry_run:
        return {
            "status": "dry_run",
            "device_name": safe_name,
            "host": clean_ip,
            "backup_path": rel_backup,
            "command_count": len(commands),
            "preview_commands": commands[:25],
        }

    pre_backup = None
    if backup_before:
        try:
            pre_backup = create_backup(
                host=clean_ip,
                username=username,
                password=password,
                secret=secret,
                device_name=safe_name,
                port=port,
                timeout=timeout,
                operator=operator,
                reason="pre_restore",
            )
        except BackupError as exc:
            raise RestoreError("Backup pré-restauração falhou: {}".format(exc))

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
            output = conn.send_config_set(commands, read_timeout=60)
            saved = False
            if save_memory:
                conn.save_config()
                saved = True

        log_audit_event(
            action="restore_backup",
            device_name=safe_name,
            host=clean_ip,
            status="success",
            details={
                "restored_from": rel_backup,
                "command_count": len(commands),
                "saved_to_startup": saved,
                "pre_backup": pre_backup["running_backup"] if pre_backup else None,
            },
            operator=operator,
            backup_path=rel_backup,
        )

        return {
            "status": "success",
            "device_name": safe_name,
            "host": clean_ip,
            "restored_from": rel_backup,
            "command_count": len(commands),
            "saved_to_startup": saved,
            "pre_backup": pre_backup,
            "output": output,
        }
    except (SwitchConnectionError, ValidationError) as exc:
        log_audit_event(
            action="restore_backup",
            device_name=safe_name,
            host=clean_ip,
            status="error",
            details={"restored_from": rel_backup, "error": str(exc)},
            operator=operator,
            backup_path=pre_backup["running_backup"] if pre_backup else None,
        )
        raise RestoreError(str(exc))
