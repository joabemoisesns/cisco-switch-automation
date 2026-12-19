"""Atribuição de interfaces Cisco IOS a VLANs em modo access com dry-run e auditoria."""

from backend.backup import BackupError, create_backup
from backend.connection import SwitchConnectionError, switch_session
from backend.logger import get_logger, log_audit_event
from backend.validators import (
    ValidationError,
    validate_interface_name,
    validate_ipv4,
    validate_vlan_id,
)


logger = get_logger("access", "app.log")


class AccessOperationError(RuntimeError):
    """Erro durante operações de porta access no switch."""


def build_access_commands(interface, vlan_id, voice_vlan=None):
    """Gera comandos Cisco IOS para atribuir uma interface a uma VLAN de acesso."""
    iface = validate_interface_name(interface)
    vid = validate_vlan_id(vlan_id)
    cmds = [
        "interface {}".format(iface),
        "switchport mode access",
        "switchport access vlan {}".format(vid),
    ]
    if voice_vlan is not None and str(voice_vlan).strip() != "":
        vvid = validate_vlan_id(voice_vlan)
        cmds.append("switchport voice vlan {}".format(vvid))
    cmds.append("exit")
    return cmds


def _check_ios_output(output):
    """Detecta erros devolvidos pelo Cisco IOS na aplicação de porta access."""
    markers = (
        "% Invalid input",
        "% Ambiguous command",
        "% Incomplete command",
        "Command authorization failed",
    )
    for marker in markers:
        if marker.lower() in (output or "").lower():
            raise AccessOperationError("IOS recusou o comando de access: {}".format(marker))


def apply_access_change(
    host,
    username,
    password,
    interface,
    vlan_id,
    voice_vlan=None,
    secret="",
    device_name="SWITCH",
    port=22,
    timeout=20,
    operator="system",
    dry_run=False,
    backup_before=True,
):
    """Executa ou simula (dry-run) atribuição de interface access com backup e auditoria."""
    clean_ip = validate_ipv4(host)
    iface = validate_interface_name(interface)
    vid = validate_vlan_id(vlan_id)
    commands = build_access_commands(iface, vid, voice_vlan=voice_vlan)

    if dry_run:
        return {
            "status": "dry_run",
            "action": "access_assign",
            "device_name": device_name,
            "host": clean_ip,
            "interface": iface,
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
                reason="pre_access_assign",
            )
        except BackupError as exc:
            raise AccessOperationError("Backup pré-alteração falhou: {}".format(exc))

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
            verification = conn.send_command("show interfaces {} switchport".format(iface))

        backup_path = backup_info["running_backup"] if backup_info else None
        log_audit_event(
            action="access_assign",
            device_name=device_name,
            host=clean_ip,
            status="success",
            details={
                "interface": iface,
                "vlan_id": vid,
                "voice_vlan": voice_vlan,
                "commands": commands,
            },
            operator=operator,
            backup_path=backup_path,
        )

        return {
            "status": "success",
            "action": "access_assign",
            "device_name": device_name,
            "host": clean_ip,
            "interface": iface,
            "vlan_id": vid,
            "commands": commands,
            "backup": backup_info,
            "output": output,
            "verification": verification,
        }
    except (SwitchConnectionError, ValidationError, AccessOperationError) as exc:
        log_audit_event(
            action="access_assign",
            device_name=device_name,
            host=clean_ip,
            status="error",
            details={"interface": iface, "vlan_id": vid, "error": str(exc)},
            operator=operator,
            backup_path=backup_info["running_backup"] if backup_info else None,
        )
        raise AccessOperationError(str(exc))
