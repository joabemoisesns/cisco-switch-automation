"""Gerenciamento de conexões SSH com switches Cisco IOS via Netmiko."""

from contextlib import contextmanager

from netmiko import ConnectHandler
from netmiko import NetmikoAuthenticationException, NetmikoTimeoutException

from backend.logger import get_logger, log_audit_event
from backend.validators import validate_ipv4


logger = get_logger("connection", "app.log")


class SwitchConnectionError(RuntimeError):
    """Erro de conexão ou autenticação com o switch."""


def build_device_params(
    host,
    username,
    password,
    secret="",
    device_name="SWITCH",
    port=22,
    timeout=15,
    auth_timeout=15,
):
    """Monta o dicionário de parâmetros para o Netmiko."""
    clean_ip = validate_ipv4(host)
    if not username or not str(username).strip():
        raise SwitchConnectionError("Usuário SSH é obrigatório.")
    if not password:
        raise SwitchConnectionError("Senha SSH é obrigatória.")

    params = {
        "device_type": "cisco_ios",
        "host": clean_ip,
        "username": str(username).strip(),
        "password": password,
        "port": int(port),
        "timeout": int(timeout),
        "auth_timeout": int(auth_timeout),
        "fast_cli": False,
    }
    if secret:
        params["secret"] = secret

    return params


@contextmanager
def switch_session(
    host,
    username,
    password,
    secret="",
    device_name="SWITCH",
    port=22,
    timeout=15,
    operator="system",
):
    """Context manager que abre sessão SSH, entra em enable e desconecta ao final."""
    conn = None
    clean_ip = validate_ipv4(host)
    try:
        params = build_device_params(
            host=clean_ip,
            username=username,
            password=password,
            secret=secret,
            device_name=device_name,
            port=port,
            timeout=timeout,
        )
        logger.info("Conectando via SSH ao switch %s (%s:%s)", device_name, clean_ip, port)
        conn = ConnectHandler(**params)

        if secret and not conn.check_enable_mode():
            conn.enable()

        yield conn
    except NetmikoAuthenticationException as exc:
        msg = "Falha de autenticação SSH em {} ({})".format(device_name, clean_ip)
        logger.error("%s: %s", msg, exc)
        log_audit_event(
            action="ssh_connect",
            device_name=device_name,
            host=clean_ip,
            status="error",
            details={"reason": "authentication_failed"},
            operator=operator,
        )
        raise SwitchConnectionError(msg)
    except NetmikoTimeoutException as exc:
        msg = "Timeout SSH ao conectar em {} ({})".format(device_name, clean_ip)
        logger.error("%s: %s", msg, exc)
        log_audit_event(
            action="ssh_connect",
            device_name=device_name,
            host=clean_ip,
            status="error",
            details={"reason": "timeout"},
            operator=operator,
        )
        raise SwitchConnectionError(msg)
    except SwitchConnectionError:
        raise
    except Exception as exc:
        msg = "Erro inesperado na sessão SSH com {} ({})".format(device_name, clean_ip)
        logger.error("%s: %s", msg, exc)
        log_audit_event(
            action="ssh_connect",
            device_name=device_name,
            host=clean_ip,
            status="error",
            details={"reason": "unexpected_error"},
            operator=operator,
        )
        raise SwitchConnectionError(msg)
    finally:
        if conn is not None:
            try:
                conn.disconnect()
                logger.info("Sessão SSH encerrada com %s (%s)", device_name, clean_ip)
            except Exception as exc:
                logger.warning("Falha ao desconectar de %s (%s): %s", device_name, clean_ip, exc)


def test_ssh_connection(
    host,
    username,
    password,
    secret="",
    device_name="SWITCH",
    port=22,
    timeout=15,
    operator="system",
):
    """Testa conectividade SSH e retorna resumo do prompt/hostname."""
    with switch_session(
        host=host,
        username=username,
        password=password,
        secret=secret,
        device_name=device_name,
        port=port,
        timeout=timeout,
        operator=operator,
    ) as conn:
        prompt = conn.find_prompt()
        log_audit_event(
            action="ssh_test",
            device_name=device_name,
            host=validate_ipv4(host),
            status="success",
            details={"prompt": prompt},
            operator=operator,
        )
        return {"connected": True, "prompt": prompt}
