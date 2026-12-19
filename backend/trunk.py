"""Gerenciamento de portas trunk em switches Cisco IOS com dry-run e auditoria."""

from backend.backup import BackupError, create_backup
from backend.connection import SwitchConnectionError, switch_session
from backend.logger import get_logger, log_audit_event
from backend.validators import (
    ValidationError,
    validate_confirmation_token,
    validate_interface_name,
    validate_ipv4,
    validate_vlan_id,
    validate_vlan_list,
)


logger = get_logger("trunk", "app.log")


class TrunkOperationError(RuntimeError):
    """Erro durante operações de trunk no switch."""


def build_trunk_commands(
    interface,
    allowed_vlans,
    native_vlan=None,
    mode="set",
    encapsulation="dot1q",
):
    """Gera comandos Cisco IOS para configurar ou atualizar uma porta trunk."""
    iface = validate_interface_name(interface)
    vlans = validate_vlan_list(allowed_vlans)
    mode_norm = (mode or "set").strip().lower()
    encap_norm = (encapsulation or "dot1q").strip().lower()

    if encap_norm != "dot1q":
        raise ValidationError("Encapsulamento não suportado: '{}'. Use 'dot1q'.".format(encapsulation))

    cmds = [
        "interface {}".format(iface),
        "switchport trunk encapsulation dot1q",
        "switchport mode trunk",
    ]

    if mode_norm == "set":
        cmds.append("switchport trunk allowed vlan {}".format(vlans))
    elif mode_norm == "add":
        cmds.append("switchport trunk allowed vlan add {}".format(vlans))
    elif mode_norm == "remove":
        cmds.append("switchport trunk allowed vlan remove {}".format(vlans))
    else:
        raise ValidationError(
            "Modo de trunk inválido: '{}'. Use 'set', 'add' ou 'remove'.".format(mode)
        )

    if native_vlan is not None and str(native_vlan).strip() != "":
        native_id = validate_vlan_id(native_vlan)
        cmds.append("switchport trunk native vlan {}".format(native_id))

    cmds.append("exit")
    return cmds


def apply_trunk_change(
    host,
    username,
    password,
    interface,
    allowed_vlans,
    native_vlan=None,
    mode="set",
    encapsulation="dot1q",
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
    """Executa ou simula (dry-run) configuração de trunk com backup e auditoria."""
    clean_ip = validate_ipv4(host)
    iface = validate_interface_name(interface)
    mode_norm = (mode or "set").strip().lower()
    commands = build_trunk_commands(
        interface=iface,
        allowed_vlans=allowed_vlans,
        native_vlan=native_vlan,
        mode=mode_norm,
        encapsulation=encapsulation,
    )

    if mode_norm == "remove":
        validate_confirmation_token(confirmation_token, expected_token)

    if dry_run:
        return {
            "status": "dry_run",
            "action": "trunk_{}".format(mode_norm),
            "device_name": device_name,
            "host": clean_ip,
            "interface": iface,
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
                reason="pre_trunk_{}".format(mode_norm),
            )
        except BackupError as exc:
            raise TrunkOperationError("Backup pré-alteração falhou: {}".format(exc))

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
            verification = conn.send_command("show interfaces {} switchport".format(iface))

        backup_path = backup_info["running_backup"] if backup_info else None
        log_audit_event(
            action="trunk_{}".format(mode_norm),
            device_name=device_name,
            host=clean_ip,
            status="success",
            details={
                "interface": iface,
                "allowed_vlans": allowed_vlans,
                "native_vlan": native_vlan,
                "commands": commands,
            },
            operator=operator,
            backup_path=backup_path,
        )

        return {
            "status": "success",
            "action": "trunk_{}".format(mode_norm),
            "device_name": device_name,
            "host": clean_ip,
            "interface": iface,
            "commands": commands,
            "backup": backup_info,
            "output": output,
            "verification": verification,
        }
    except (SwitchConnectionError, ValidationError) as exc:
        log_audit_event(
            action="trunk_{}".format(mode_norm),
            device_name=device_name,
            host=clean_ip,
            status="error",
            details={"interface": iface, "error": str(exc)},
            operator=operator,
            backup_path=backup_info["running_backup"] if backup_info else None,
        )
        raise TrunkOperationError(str(exc))
