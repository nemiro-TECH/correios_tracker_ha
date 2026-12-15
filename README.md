# Correios Tracker para Home Assistant

Uma integração personalizada (Custom Component) robusta e assíncrona para rastrear encomendas dos Correios diretamente no Home Assistant, utilizando a API da [Wonca Labs](https://labs.wonca.com.br/).

> 🎨 **Cartão Lovelace incluído:** a partir da versão 0.2.0 o cartão `custom:correios-tracker-card` faz parte desta integração (padrão do Home Assistant: backend e frontend no mesmo pacote). Não é preciso instalar mais nada no HACS > Frontend.

---

## ✨ Funcionalidades

- **Configuração 100% via UI:** Sem necessidade de editar ficheiros `configuration.yaml`.
- **Organização por Dispositivos (Devices):** Cada encomenda é agrupada num "Dispositivo" contendo as suas respetivas entidades, facilitando a gestão.
- **Entidades Detalhadas:**
  - `sensor.[codigo]_status`: Mostra o status atual e possui atributos ricos (`localizacao`, `movimentacoes`, `ultima_atualizacao`).
  - `binary_sensor.[codigo]_entregue`: Sensor binário (`on`/`off`) perfeito para criar automações simples de "Entregue" ou "Em trânsito".
- **Cartão Lovelace embutido:** a integração serve e carrega automaticamente o cartão `custom:correios-tracker-card` — lista as encomendas, mostra se foram entregues e permite adicionar, editar e remover pacotes direto do painel.
- **Gestão via Serviços:** Adicione e remova pacotes através dos serviços `correios_tracker.add_package` e `correios_tracker.remove_package` sem precisar reiniciar o sistema.

---

## 🔑 Pré-requisitos

Esta integração consome a API RESTful da Wonca Labs para garantir estabilidade e evitar bloqueios de IP (captchas) comuns no site dos Correios.

1. Aceda a [labs.wonca.com.br](https://labs.wonca.com.br/) e crie uma conta.
2. Gere uma chave de API. Vai precisar dela durante a instalação no Home Assistant.

---

## 🛠️ Instalação

### Opção 1: Via HACS (Recomendado)

O [HACS](https://hacs.xyz/) é a melhor forma de manter a sua integração atualizada automaticamente.

[![Adicionar ao HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nemiro-TECH&repository=correios_tracker_ha&category=integration)

**Instalação Manual no HACS:**
1. Abra o **HACS** no seu Home Assistant.
2. Navegue até à secção **Integrações**.
3. Clique nos três pontos (`⋮`) no canto superior direito e selecione **Repositórios personalizados**.
4. Adicione o URL: `https://github.com/nemiro-TECH/correios_tracker_ha` e escolha a categoria **Integração**.
5. Clique em **Adicionar** e, de seguida, clique em **Transferir** (Download).
6. **Reinicie o Home Assistant.**

### Opção 2: Instalação Manual (Avançado)
1. Faça o download do repositório (ficheiro `.zip` da última Release).
2. Extraia o conteúdo e copie a pasta `correios_tracker` para dentro do diretório `custom_components/` do seu Home Assistant.
3. **Reinicie o Home Assistant.**

---

## ⚙️ Configuração

1. No Home Assistant, vá a **Configurações** > **Dispositivos e Serviços**.
2. Clique no botão **+ Adicionar Integração** no canto inferior direito.
3. Pesquise por **Correios Tracker**.
4. Insira a sua **Chave de API** gerada na Wonca Labs.
5. Siga as instruções no ecrã para adicionar o seu primeiro pacote (Código de Rastreio e Apelido).

Para adicionar, editar ou remover pacotes posteriormente, clique em **Configurar** no cartão da integração, use o cartão Lovelace (abaixo) ou exclua o dispositivo do pacote em **Dispositivos**.

---

## 🎨 Cartão Lovelace

O cartão é instalado junto com a integração e carregado automaticamente — não é preciso adicionar recursos em **Dashboards > Recursos**. Depois de instalar/atualizar, recarregue a página do navegador (Ctrl+F5).

1. Edite o seu painel e clique em **Adicionar cartão**.
2. Procure por **Correios Tracker Card**, ou use o editor YAML:

```yaml
type: custom:correios-tracker-card
title: 📦 Minhas encomendas   # opcional
hide_delivered: false         # opcional: oculta pacotes já entregues
```

Clique numa encomenda para ver o histórico completo (atributo `movimentacoes`).

### Migrando do repositório `correios_tracker_card`

Se você instalou o cartão separado (HACS > Frontend), remova-o para não carregar duas versões:

1. No HACS, remova o repositório **Correios Tracker Card**.
2. Em **Configurações > Dashboards > Recursos**, apague o recurso `correios-tracker-card.js` (se ainda existir).
3. Recarregue o navegador. Os seus cartões `custom:correios-tracker-card` continuam funcionando sem alterações.

---

## 🤖 Exemplo de Automação

Como cada pacote cria um sensor com o histórico de movimentações, é muito fácil criar automações para ser notificado quando o estado de entrega muda.

**Notificação quando a encomenda "Saiu para entrega":**

```yaml
alias: "Notificação: Encomenda Saiu para Entrega"
description: "Avisa no telemóvel quando os Correios saem para entregar um pacote"
trigger:
  - platform: state
    entity_id: sensor.correios_aa123456789br_status
    to: "Objeto saiu para entrega ao destinatário"
action:
  - service: notify.notify
    data:
      title: "📦 Encomenda a Caminho!"
      message: "A sua encomenda ({{ state_attr('sensor.correios_aa123456789br_status', 'descricao') }}) saiu para entrega hoje!"
mode: single
```
