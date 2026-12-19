"""Aplicação Flask para automação de switches Cisco IOS."""

import os
import secrets

from flask import Flask, jsonify, render_template, request

from backend.access import AccessOperationError, apply_access_change
from backend.backup import BackupError, create_backup, list_backups
from backend.connection import SwitchConnectionError, test_ssh_connection
from backend.logger import get_logger, get_project_root
from backend.restore import RestoreError, restore_backup
from backend.trunk import TrunkOperationError, apply_trunk_change
from backend.validators import ValidationError
from backend.vlan import VlanOperationError, apply_vlan_change, apply_vlans_bulk


app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
logger = get_logger("web", "app.log")


def _auth_payload(data):
    """Extrai credenciais do request sem armazenar em sessão."""
    return {
        "host": data.get("host", ""),
        "username": data.get("username", ""),
        "password": data.get("password", ""),
        "secret": data.get("secret", ""),
        "device_name": data.get("device_name", "SWITCH"),
        "port": int(data.get("port", 22) or 22),
        "operator": data.get("operator", "web_user"),
    }


@app.route("/", methods=["GET"])
def index():
    """Renderiza o painel principal (se existir template) ou status JSON."""
    template_path = os.path.join(app.root_path, "templates", "index.html")
    if os.path.isfile(template_path):
        return render_template("index.html")
    return jsonify({"status": "ok", "service": "cisco-switch-automation"})


@app.route("/api/health", methods=["GET"])
def health():
    """Verifica saúde do serviço."""
    return jsonify({"status": "ok"})


@app.route("/api/ssh-test", methods=["POST"])
def api_ssh_test():
    """Testa conectividade SSH com o switch."""
    data = request.get_json(silent=True) or request.form.to_dict()
    auth = _auth_payload(data)
    try:
        result = test_ssh_connection(
            host=auth["host"],
            username=auth["username"],
            password=auth["password"],
            secret=auth["secret"],
            device_name=auth["device_name"],
            port=auth["port"],
            operator=auth["operator"],
        )
        return jsonify(result)
    except (ValidationError, SwitchConnectionError) as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400


@app.route("/api/vlan", methods=["POST"])
def api_vlan():
    """Cria ou remove VLAN (suporta dry_run e confirmação em 2 etapas)."""
    data = request.get_json(silent=True) or request.form.to_dict()
    auth = _auth_payload(data)
    dry_run = bool(data.get("dry_run", False))
    action = data.get("action", "create")
    backup_before = bool(data.get("backup_before", True))

    try:
        result = apply_vlan_change(
            host=auth["host"],
            username=auth["username"],
            password=auth["password"],
            vlan_id=data.get("vlan_id"),
            action=action,
            name=data.get("name"),
            secret=auth["secret"],
            device_name=auth["device_name"],
            port=auth["port"],
            operator=auth["operator"],
            dry_run=dry_run,
            backup_before=backup_before,
            confirmation_token=data.get("confirmation_token"),
            expected_token=data.get("expected_token"),
        )
        return jsonify(result)
    except (ValidationError, VlanOperationError) as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400


@app.route("/api/access", methods=["POST"])
def api_access():
    """Atribui interface a uma VLAN em modo access (suporta dry_run)."""
    data = request.get_json(silent=True) or request.form.to_dict()
    auth = _auth_payload(data)
    dry_run = bool(data.get("dry_run", False))
    backup_before = bool(data.get("backup_before", True))

    try:
        result = apply_access_change(
            host=auth["host"],
            username=auth["username"],
            password=auth["password"],
            interface=data.get("interface"),
            vlan_id=data.get("vlan_id"),
            voice_vlan=data.get("voice_vlan"),
            secret=auth["secret"],
            device_name=auth["device_name"],
            port=auth["port"],
            operator=auth["operator"],
            dry_run=dry_run,
            backup_before=backup_before,
        )
        return jsonify(result)
    except (ValidationError, AccessOperationError) as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400


@app.route("/api/trunk", methods=["POST"])
def api_trunk():
    """Configura porta trunk (suporta dry_run, set/add/remove e native VLAN)."""
    data = request.get_json(silent=True) or request.form.to_dict()
    auth = _auth_payload(data)
    dry_run = bool(data.get("dry_run", False))
    mode = data.get("mode", "set")
    backup_before = bool(data.get("backup_before", True))

    try:
        result = apply_trunk_change(
            host=auth["host"],
            username=auth["username"],
            password=auth["password"],
            interface=data.get("interface"),
            allowed_vlans=data.get("allowed_vlans"),
            native_vlan=data.get("native_vlan"),
            mode=mode,
            encapsulation=data.get("encapsulation", "dot1q"),
            secret=auth["secret"],
            device_name=auth["device_name"],
            port=auth["port"],
            operator=auth["operator"],
            dry_run=dry_run,
            backup_before=backup_before,
            confirmation_token=data.get("confirmation_token"),
            expected_token=data.get("expected_token"),
        )
        return jsonify(result)
    except (ValidationError, TrunkOperationError) as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400


@app.route("/api/backups", methods=["GET", "POST"])
def api_backups():
    """Lista ou cria backups de configuração."""
    if request.method == "GET":
        device_name = request.args.get("device_name")
        try:
            items = list_backups(device_name=device_name)
            return jsonify({"backups": items})
        except ValidationError as exc:
            return jsonify({"status": "error", "error": str(exc)}), 400

    data = request.get_json(silent=True) or request.form.to_dict()
    auth = _auth_payload(data)
    try:
        result = create_backup(
            host=auth["host"],
            username=auth["username"],
            password=auth["password"],
            secret=auth["secret"],
            device_name=auth["device_name"],
            port=auth["port"],
            operator=auth["operator"],
            include_startup=bool(data.get("include_startup", False)),
            reason=data.get("reason", "manual_api"),
        )
        return jsonify(result)
    except (ValidationError, BackupError) as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400


@app.route("/api/restore", methods=["POST"])
def api_restore():
    """Restaura backup com suporte a dry_run e confirmação em 2 etapas."""
    data = request.get_json(silent=True) or request.form.to_dict()
    auth = _auth_payload(data)
    dry_run = bool(data.get("dry_run", False))
    try:
        result = restore_backup(
            host=auth["host"],
            username=auth["username"],
            password=auth["password"],
            backup_path=data.get("backup_path"),
            secret=auth["secret"],
            device_name=auth["device_name"],
            port=auth["port"],
            operator=auth["operator"],
            dry_run=dry_run,
            backup_before=bool(data.get("backup_before", True)),
            save_memory=bool(data.get("save_memory", False)),
            confirmation_token=data.get("confirmation_token"),
            expected_token=data.get("expected_token"),
        )
        return jsonify(result)
    except (ValidationError, RestoreError) as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400



@app.route("/api/vlans/bulk", methods=["POST"])
def api_vlans_bulk():
    """Cria ou remove várias VLANs em lote (ex.: '10,20,30-32')."""
    data = request.get_json(silent=True) or request.form.to_dict()
    auth = _auth_payload(data)
    dry_run = bool(data.get("dry_run", False))
    action = data.get("action", "create")
    backup_before = bool(data.get("backup_before", True))

    try:
        result = apply_vlans_bulk(
            host=auth["host"],
            username=auth["username"],
            password=auth["password"],
            vlans_spec=data.get("vlans") or data.get("vlan_ids"),
            action=action,
            name_prefix=data.get("name_prefix", "VLAN"),
            secret=auth["secret"],
            device_name=auth["device_name"],
            port=auth["port"],
            operator=auth["operator"],
            dry_run=dry_run,
            backup_before=backup_before,
            confirmation_token=data.get("confirmation_token"),
            expected_token=data.get("expected_token"),
        )
        return jsonify(result)
    except (ValidationError, VlanOperationError) as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400

@app.route("/api/audit-logs", methods=["GET"])
def api_audit_logs():
    """Retorna as últimas linhas do log de auditoria."""
    limit = min(int(request.args.get("limit", 50) or 50), 500)
    audit_path = os.path.join(get_project_root(), "logs", "audit.log")
    if not os.path.isfile(audit_path):
        return jsonify({"lines": []})
    with open(audit_path, "r", encoding="utf-8") as fh:
        lines = fh.read().splitlines()[-limit:]
    return jsonify({"lines": lines})


if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "0.0.0.0")
    port = int(os.environ.get("FLASK_PORT", "5000"))
    logger.info("Iniciando servidor Flask em %s:%s", host, port)
    app.run(host=host, port=port, debug=False)
