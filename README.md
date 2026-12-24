# Cisco Switch Automation (Parte 1)

Automacao web em Python/Flask e Netmiko para switches Cisco IOS (validada em laboratorio com `SW2` no Ubuntu 18.04, Python 3.6, Flask 1.1.4, Netmiko 3.4.0 e Paramiko 2.12.0).

## Funcionalidades
- Conexao SSH compativel com cifras/KEX legados de IOS.
- Criacao e remocao unitaria de VLANs via `POST /api/vlan` (1 VLAN por execucao; ex.: `10` -> `VLAN_DADOS`, `20` -> `VLAN_VOZ`, `50` -> `VLAN_SEGURANCA`).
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

## Observações operacionais (atualizado)
- Criação de VLAN via UI/API é unitária (1 VLAN por execução em `POST /api/vlan`; ex.: `10` -> `VLAN_DADOS`, `20` -> `VLAN_VOZ`, `50` -> `VLAN_SEGURANCA`).
- O campo `Device Name` (`SW2_AUTOMATIZADO`) identifica logs, auditoria e diretório de backup (`backups/SW2_AUTOMATIZADO/`), mas não altera o `hostname` no IOS.
- Evidências em vídeo ficam fora do Git (linkadas externamente ou em release).
