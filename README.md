# Cisco Switch Automation (Parte 1)

Automacao web em Python/Flask e Netmiko para switches Cisco IOS (validada em laboratorio com `SW2` no Ubuntu 18.04, Python 3.6, Flask 1.1.4, Netmiko 3.4.0 e Paramiko 2.12.0).

## Funcionalidades
- Conexao SSH compativel com cifras/KEX legados de IOS.
- Criacao e remocao de VLANs (individual e em lote via `POST /api/vlans/bulk`, ex.: `10,20,30-32`).
- Configuracao de portas `access` (com suporte opcional a Voice VLAN) e `trunk`.
- Modo `dry-run` para pre-visualizacao de comandos antes da aplicacao.
- Confirmacao em duas etapas para acoes destrutivas (`delete`).
- Backup previo automatico em `backups/` e auditoria em `logs/audit.log`.

## Execucao rapida
python3.6 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py

Acesse `http://127.0.0.1:5000/`, teste o SSH, valide em `dry-run` e so entao aplique.

## Observacoes
- Nao use `read_timeout` em `send_command()` com Netmiko 3.4.0.
- Apos alteracoes em lote no switch, execute `write memory` no IOS se precisar persistir apos reload.
- Nao versione credenciais, `logs/` nem snapshots de `backups/`.
