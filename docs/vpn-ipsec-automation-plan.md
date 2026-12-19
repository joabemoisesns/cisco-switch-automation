# Plano de Automação — VPN IPsec Site-to-Site (FortiGate ↔ Palo Alto)

## 1. Definição de Parâmetros
- **Endereços IP WAN (exemplo):** FortiGate `203.0.113.1/30` ↔ Palo Alto `198.51.100.1/30`
- **Rede de túnel (route-based):** `169.255.1.0/30`
  - FortiGate (extremidade local): `169.255.1.1/30`
  - Palo Alto (extremidade remota): `169.255.1.2/30`
- **Redes locais (exemplo):** LAN FortiGate `10.10.0.0/16` ↔ LAN Palo Alto `10.20.0.0/16`
- **Proposta Phase 1 (IKEv2):** AES-256, SHA-256, DH Group 14, DPD ativo
- **Proposta Phase 2 (IPsec):** ESP AES-256, SHA-256, PFS Group 14
- **Segredos (PSK / tokens):** injetados via variáveis de ambiente ou cofre (nunca versionados no Git)

## 2. Ferramentas e APIs
- **FortiGate (FortiOS):** REST API (`cmdb` para objetos/fases/políticas e `monitor` para estado de SAs), Ansible (`fortinet.fortios`) e SSH/CLI para diagnóstico.
- **Palo Alto (PAN-OS):** XML API / REST API, Panorama (gestão centralizada), `pan-os-python` / `paloaltonetworks.panos` e SSH/CLI operacional.
- **Automação/Controle:** Python 3.6+ (compatível com o ambiente do lab), Git/GitHub, backups locais com timestamp e logs mascarados.

## 3. Passos de Automação
1. **Pré-checagem e backup:** validar alcance de gerência, coletar snapshot atual e salvar backup local antes de qualquer escrita.
2. **Dry-run / plano:** renderizar objetos de rede, interfaces de túnel (`tunnel.1` / IPsec interface) e perfis IKEv2/IPsec.
3. **Provisionamento (com confirmação em 2 etapas para alterações/remoções):** criar Phase 1 e Phase 2 no FortiGate e equivalentes no Palo Alto.
4. **Roteamento e políticas:** configurar rotas para `169.255.1.0/30` e prefixos LAN, políticas de firewall e exclusão de NAT/SNAT indevido.
5. **Ativação e rollback:** subir o túnel; em falha, reverter políticas e fases na ordem inversa a partir do backup.

## 4. Considerações Específicas (Ambiente Heterogêneo)
- Mapeamento de entidades distintas (`phase1-interface`/`phase2-interface` vs. `IKE Gateway`/`IPSec Crypto Profile`/`Tunnel Interface`).
- Alinhamento estrito de lifetimes, `DH group`, `NAT-T`, `DPD` e `MTU`/MSS clamping para evitar fragmentação.
- Janela de mudança coordenada e proibição de credenciais em texto claro.

## 5. Validação de Configuração e Alertas
- **Verificação FortiGate:** `get vpn ipsec tunnel summary`, `diagnose vpn ike gateway list`, `get router info routing-table all` e endpoint `/api/v2/monitor/vpn/ipsec`.
- **Verificação Palo Alto:** `show vpn ike-sa`, `show vpn ipsec-sa`, `show routing route` e consultas XML/REST API.
- **Alertas:** registrar divergências (SA inativa, rota ausente, erro HTTP) em log estruturado e disparar notificação (webhook, e-mail ou incidente).
