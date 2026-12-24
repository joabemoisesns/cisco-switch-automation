# Cisco Switch Automation
## Plano de Projeto e Relatório Técnico

**Tecnologias:** Python, Flask e Netmiko  
**Ambiente:** Ubuntu 18.04 / Python 3.6  
**Equipamento de laboratório:** Cisco IOS — SW2

---

## 1. Visão geral

Aplicação web desenvolvida em Python para automatizar tarefas operacionais em switches Cisco IOS. Integra Flask e Netmiko para executar operações de configuração e consulta remotamente por SSH.

## 2. Objetivos

- Criar e remover VLANs.
- Configurar interfaces access e trunk.
- Executar operações em lote de VLANs.
- Estabelecer conexões SSH com equipamentos Cisco.
- Gerar backups de configurações.
- Pré-visualizar comandos com dry-run.
- Registrar operações em logs de auditoria.

## 3. Arquitetura

| Camada | Responsabilidade |
|---|---|
| Frontend | Interface web |
| Flask | Rotas HTTP e API |
| Backend Python | Regras de negócio e configuração |
| Netmiko | Comunicação SSH com switches |
| Backup | Coleta e armazenamento de configurações |
| Logger | Auditoria e eventos |

Fluxo: Usuário → Interface Web → Flask → Backend → Netmiko/SSH → Switch Cisco IOS.

## 4. Estrutura do projeto

```text
cisco-switch-automation/
├── app.py
├── backend/
│   ├── access.py
│   ├── backup.py
│   ├── connection.py
│   ├── logger.py
│   ├── restore.py
│   ├── trunk.py
│   ├── validators.py
│   └── vlan.py
├── docs/
├── frontend/templates/index.html
├── requirements.txt
├── README.md
└── .gitignore
```

## 5. Funcionalidades

### VLANs
- Criação e remoção individual.
- Operações em lote pela API.
- Validação dos parâmetros.

### Interfaces Access
- Configuração do modo access.
- Associação de VLAN de dados.
- Suporte opcional a Voice VLAN.

### Interfaces Trunk
- Configuração do modo trunk.
- Definição de VLAN nativa.
- Inclusão e remoção de VLANs permitidas.

### Backup e restauração
- Coleta de running-config.
- Coleta opcional de startup-config.
- Armazenamento por dispositivo.
- Listagem e pré-visualização de restauração.

O backup não representa uma cópia integral do equipamento e não inclui arquivos como vlan.dat.

### Dry-run e auditoria
O dry-run permite visualizar comandos planejados antes da execução. A aplicação também registra operações e eventos em logs de auditoria. A pré-visualização não substitui revisão e aprovação operacional.

## 6. Endpoints da API

| Endpoint | Finalidade |
|---|---|
| `/` | Interface web |
| `/api/health` | Verificação da aplicação |
| `/api/ssh-test` | Teste SSH |
| `/api/vlan` | Gerenciamento individual de VLAN |
| `/api/vlans/bulk` | Gerenciamento em lote |
| `/api/access` | Configuração access |
| `/api/trunk` | Configuração trunk |
| `/api/backups` | Consulta de backups |
| `/api/restore` | Restauração |
| `/api/audit-logs` | Consulta de auditoria |

## 7. Fluxo operacional

1. Acessar a interface web.
2. Informar os parâmetros de conexão SSH.
3. Testar a conectividade.
4. Selecionar a operação.
5. Informar os parâmetros.
6. Executar dry-run e revisar os comandos.
7. Aplicar a alteração.
8. Validar o resultado diretamente no switch.
9. Consultar auditoria e backups.

## 8. Tecnologias e dependências

| Componente | Versão |
|---|---|
| Sistema operacional | Ubuntu 18.04 |
| Python | 3.6 |
| Flask | 1.1.4 |
| Netmiko | 3.4.0 |
| Paramiko | 2.12.0 |
| Equipamento | Cisco IOS |

As dependências estão fixadas em `requirements.txt`.

## 9. Instalação e execução

```bash
python3.6 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Acessar `http://127.0.0.1:5000/` no navegador.

## 10. Validação em laboratório

O projeto foi validado em laboratório virtual com o switch Cisco IOS SW2. Foram exercitados conectividade SSH, gerenciamento de VLANs, configuração de interfaces, geração de backups e pré-visualização de comandos.

A validação refere-se ao laboratório utilizado e não representa certificação de compatibilidade com todos os modelos ou versões de IOS.

## 11. Segurança e limitações

- Não publicar credenciais, tokens ou arquivos `.env`.
- Não versionar logs e backups operacionais.
- Utilizar credenciais SSH com privilégios adequados.
- Revisar comandos antes de aplicar alterações.
- Implementar autenticação e autorização robustas antes do uso em produção.
- Validar o resultado das operações diretamente no equipamento.

A restauração pode ter aplicação parcial caso o IOS rejeite algum comando. O dry-run é uma pré-visualização, não uma garantia de segurança.

## 12. Conclusão

O Cisco Switch Automation demonstra a integração entre Python, Flask e Netmiko para automatizar tarefas recorrentes de administração de redes Cisco. A solução reúne gerenciamento de VLANs, configuração de interfaces, comunicação SSH, backup e auditoria em uma aplicação modular.

O projeto demonstra conhecimentos de infraestrutura de redes, administração de switches, automação com Python e integração entre aplicações e equipamentos.

---

**Projeto:** Cisco Switch Automation  
**Escopo:** Parte 1 — Automação de switches Cisco IOS  
**Repositório:** https://github.com/joabemoisesns/cisco-switch-automation
