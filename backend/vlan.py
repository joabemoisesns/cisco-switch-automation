"""Gerenciamento de VLANs em switches Cisco IOS com dry-run e auditoria."""

from backend.backup import BackupError, create_backup
from backend.connection import SwitchConnectionError, switch_session
from backend.logger import get_logger, log_audit_event
from backend.validators import (
    ValidationError,
    validate_confirmation_token,
    validate_ipv4,
    validate_vlan_id,
    validate_vlan_name,
)


logger = get_logger("vlan", "app.log")


class VlanOperationError(RuntimeError):
    """Erro durante operações de VLAN no switch."""


def build_vlan_create_commands(vlan_id, name):
    """Gera comandos Cisco IOS para criar ou atualizar uma VLAN."""
    vid = validate_vlan_id(vlan_id)
    clean_name = validate_vlan_name(name)
    return [
        "vlan {}".format(vid),
        "name {}".format(clean_name),
        "exit",
    ]


def build_vlan_delete_commands(vlan_id):
    """Gera comando Cisco IOS para remover uma VLAN."""
    vid = validate_vlan_id(vlan_id)
    return ["no vlan {}".format(vid)]


def _check_ios_output(output):
    """Detecta mensagens de erro comuns do Cisco IOS na saída de configuração."""
    markers = (
        "% Invalid input",
        "% Ambiguous command",
        "% Incomplete command",
        "Command authorization failed",
        "VTP VLAN configuration not allowed",
    )
    for marker in markers:
        if marker.lower() in (output or "").lower():
            raise VlanOperationError("IOS recusou o comando de VLAN: {}".format(marker))


def apply_vlan_change(
    host,
    username,
    password,
    vlan_id,
    action="create",
    name=None,
    secret="",
    device_name="SWITCH",
    port=22,
    timeout=20,
    operator="system",
    dry_run=False,
    backup_before=True,
    confirmation_token=None,
    expected_token=None,
):
    """Executa ou simula (dry-run) criação/remoção de VLAN com backup e auditoria."""
    clean_ip = validate_ipv4(host)
    vid = validate_vlan_id(vlan_id)
    action_norm = (action or "").strip().lower()

    if action_norm == "create":
        commands = build_vlan_create_commands(vid, name)
    elif action_norm == "delete":
        validate_confirmation_token(confirmation_token, expected_token)
        commands = build_vlan_delete_commands(vid)
    else:
        raise ValidationError("Ação de VLAN inválida: '{}'. Use 'create' ou 'delete'.".format(action))

    if dry_run:
        return {
            "status": "dry_run",
            "action": "vlan_{}".format(action_norm),
            "device_name": device_name,
            "host": clean_ip,
            "vlan_id": vid,
            "commands": commands,
        }

    backup_info = None
    if backup_before:
        try:
            backup_info = create_backup(
                host=clean_ip,
                username=username,
                password=password,
                secret=secret,
                device_name=device_name,
                port=port,
                timeout=timeout,
                operator=operator,
                reason="pre_vlan_{}".format(action_norm),
            )
        except BackupError as exc:
            raise VlanOperationError("Backup pré-alteração falhou: {}".format(exc))

    try:
        with switch_session(
            host=clean_ip,
            username=username,
            password=password,
            secret=secret,
            device_name=device_name,
            port=port,
            timeout=timeout,
            operator=operator,
        ) as conn:
            output = conn.send_config_set(commands)
            _check_ios_output(output)
            show_vlan = conn.send_command("show vlan brief")

        backup_path = backup_info["running_backup"] if backup_info else None
        log_audit_event(
            action="vlan_{}".format(action_norm),
            device_name=device_name,
            host=clean_ip,
            status="success",
            details={
                "vlan_id": vid,
                "name": name if action_norm == "create" else None,
                "commands": commands,
            },
            operator=operator,
            backup_path=backup_path,
        )

        return {
            "status": "success",
            "action": "vlan_{}".format(action_norm),
            "device_name": device_name,
            "host": clean_ip,
            "vlan_id": vid,
            "commands": commands,
            "backup": backup_info,
            "output": output,
            "verification": show_vlan,
        }
    except (SwitchConnectionError, ValidationError, VlanOperationError) as exc:
        log_audit_event(
            action="vlan_{}".format(action_norm),
            device_name=device_name,
            host=clean_ip,
            status="error",
            details={"vlan_id": vid, "error": str(exc)},
            operator=operator,
            backup_path=backup_info["running_backup"] if backup_info else None,
        )
        raise VlanOperationError(str(exc))


def parse_vlan_ids_spec(spec):
    """Converte '10,20,30-32' ou lista de inteiros em lista ordenada de VLAN IDs."""
    if isinstance(spec, (list, tuple, set)):
        raw_items = [str(x).strip() for x in spec]
    else:
        raw_items = [x.strip() for x in str(spec or "").split(",") if x.strip()]

    if not raw_items:
        raise ValidationError("Informe ao menos um VLAN ID ou intervalo.")

    ids = []
    for item in raw_items:
        if "-" in item:
            parts = item.split("-", 1)
            start = validate_vlan_id(parts[0].strip())
            end = validate_vlan_id(parts[1].strip())
            if end < start:
                raise ValidationError("Intervalo de VLAN inválido: {}".format(item))
            ids.extend(range(start, end + 1))
        else:
            ids.append(validate_vlan_id(item))

    # Preserva ordem sem duplicatas
    seen = set()
    ordered = []
    for vid in ids:
        if vid not in seen:
            seen.add(vid)
            ordered.append(vid)
    return ordered


def apply_vlans_bulk(
    host,
    username,
    password,
    vlans_spec,
    action="create",
    name_prefix="VLAN",
    secret="",
    device_name="SWITCH",
    port=22,
    timeout=20,
    operator="system",
    dry_run=False,
    backup_before=True,
    confirmation_token=None,
    expected_token=None,
):
    """Cria ou remove múltiplas VLANs em uma única sessão SSH com backup e auditoria."""
    clean_ip = validate_ipv4(host)
    vlan_ids = parse_vlan_ids_spec(vlans_spec)
    action_norm = (action or "").strip().lower()

    commands = []
    if action_norm == "create":
        prefix = validate_vlan_name(name_prefix)
        for vid in vlan_ids:
            vlan_name = validate_vlan_name("{}_{}".format(prefix, vid))
            commands.extend(build_vlan_create_commands(vid, vlan_name))
    elif action_norm == "delete":
        validate_confirmation_token(confirmation_token, expected_token)
        for vid in vlan_ids:
            commands.extend(build_vlan_delete_commands(vid))
    else:
        raise ValidationError("Ação de VLAN inválida: '{}'. Use 'create' ou 'delete'.".format(action))

    if dry_run:
        return {
            "status": "dry_run",
            "action": "vlan_bulk_{}".format(action_norm),
            "device_name": device_name,
            "host": clean_ip,
            "vlan_ids": vlan_ids,
            "commands": commands,
        }

    backup_info = None
    if backup_before:
        try:
            backup_info = create_backup(
                host=clean_ip,
                username=username,
                password=password,
                secret=secret,
                device_name=device_name,
                port=port,
                timeout=timeout,
                operator=operator,
                reason="pre_vlan_bulk_{}".format(action_norm),
            )
        except BackupError as exc:
            raise VlanOperationError("Backup pré-alteração falhou: {}".format(exc))

    try:
        with switch_session(
            host=clean_ip,
            username=username,
            password=password,
            secret=secret,
            device_name=device_name,
            port=port,
            timeout=timeout,
            operator=operator,
        ) as conn:
            output = conn.send_config_set(commands)
            _check_ios_output(output)
            show_vlan = conn.send_command("show vlan brief")

        backup_path = backup_info["running_backup"] if backup_info else None
        log_audit_event(
            action="vlan_bulk_{}".format(action_norm),
            device_name=device_name,
            host=clean_ip,
            status="success",
            details={"vlan_ids": vlan_ids, "commands": commands},
            operator=operator,
            backup_path=backup_path,
        )

        return {
            "status": "success",
            "action": "vlan_bulk_{}".format(action_norm),
            "device_name": device_name,
            "host": clean_ip,
            "vlan_ids": vlan_ids,
            "commands": commands,
            "backup": backup_info,
            "output": output,
            "verification": show_vlan,
        }
    except (SwitchConnectionError, ValidationError, VlanOperationError) as exc:
        log_audit_event(
            action="vlan_bulk_{}".format(action_norm),
            device_name=device_name,
            host=clean_ip,
            status="error",
            details={"vlan_ids": vlan_ids, "error": str(exc)},
            operator=operator,
            backup_path=backup_info["running_backup"] if backup_info else None,
        )
        raise VlanOperationError(str(exc))
