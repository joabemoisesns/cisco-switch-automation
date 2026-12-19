"""Validações estritas de entrada para automação de switches Cisco IOS."""

import ipaddress
import re


RESERVED_VLANS = {0, 1, 1002, 1003, 1004, 1005, 4095}
VLAN_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
INTERFACE_RE = re.compile(
    r"^(?:GigabitEthernet|TenGigabitEthernet|FastEthernet|Ethernet|Port-channel|Gi|Te|Fa|Eth|Po)\d+(?:/\d+){0,2}$",
    re.IGNORECASE,
)
VLAN_LIST_TOKEN_RE = re.compile(r"^(\d{1,4})(?:-(\d{1,4}))?$")


class ValidationError(ValueError):
    """Exceção lançada quando um parâmetro de entrada é inválido."""


def validate_ipv4(ip_str):
    """Valida um endereço IPv4 e retorna a string normalizada."""
    if not isinstance(ip_str, str) or not ip_str.strip():
        raise ValidationError("Endereço IPv4 é obrigatório.")
    candidate = ip_str.strip()
    try:
        addr = ipaddress.IPv4Address(candidate)
    except ipaddress.AddressValueError:
        raise ValidationError("Endereço IPv4 inválido: {}".format(candidate))
    return str(addr)


def validate_vlan_id(vlan_id, allow_reserved=False):
    """Valida ID de VLAN (1-4094) e bloqueia VLANs reservadas por padrão."""
    try:
        vid = int(vlan_id)
    except (TypeError, ValueError):
        raise ValidationError("VLAN ID deve ser um número inteiro.")

    if isinstance(vlan_id, bool):
        raise ValidationError("VLAN ID inválido.")

    if vid < 1 or vid > 4094:
        raise ValidationError("VLAN ID fora do intervalo permitido (1-4094): {}".format(vid))

    if not allow_reserved and vid in RESERVED_VLANS:
        raise ValidationError("VLAN ID {} é reservada e não pode ser alterada.".format(vid))

    return vid


def validate_vlan_name(name):
    """Valida nome de VLAN Cisco IOS (1-32 caracteres alfanuméricos, '_' ou '-')."""
    if not isinstance(name, str):
        raise ValidationError("Nome da VLAN deve ser texto.")
    cleaned = name.strip()
    if not VLAN_NAME_RE.match(cleaned):
        raise ValidationError(
            "Nome de VLAN inválido '{}'. Use 1-32 caracteres (letras, números, '_' ou '-').".format(cleaned)
        )
    return cleaned


def validate_interface_name(interface):
    """Valida nome de interface Cisco IOS/IOSvL2."""
    if not isinstance(interface, str) or not interface.strip():
        raise ValidationError("Interface é obrigatória.")
    cleaned = interface.strip()
    if not INTERFACE_RE.match(cleaned):
        raise ValidationError("Nome de interface inválido: {}".format(cleaned))
    return cleaned


def validate_vlan_list(vlan_list_str):
    """Valida lista de VLANs para trunk (ex.: '10,20,30-40') e retorna string limpa."""
    if not isinstance(vlan_list_str, str) or not vlan_list_str.strip():
        raise ValidationError("Lista de VLANs é obrigatória.")

    raw_tokens = [token.strip() for token in vlan_list_str.split(",")]
    normalized = []

    for token in raw_tokens:
        match = VLAN_LIST_TOKEN_RE.match(token)
        if not match:
            raise ValidationError("Formato de VLAN inválido na lista: '{}'".format(token))

        start = int(match.group(1))
        end_raw = match.group(2)

        if start < 1 or start > 4094:
            raise ValidationError("VLAN fora do intervalo (1-4094): {}".format(start))

        if end_raw is None:
            normalized.append(str(start))
        else:
            end = int(end_raw)
            if end < 1 or end > 4094 or end < start:
                raise ValidationError("Intervalo de VLAN inválido: '{}-{}'".format(start, end))
            normalized.append("{}-{}".format(start, end))

    return ",".join(normalized)


def validate_confirmation_token(provided, expected_token):
    """Valida confirmação em duas etapas para operações destrutivas."""
    if not provided or not expected_token or provided.strip() != expected_token.strip():
        raise ValidationError("Confirmação em duas etapas inválida ou ausente.")
    return True
