# Microsoft_APPS

Biblioteca desenvolvida para facilitar integrações com serviços Microsoft,
como Outlook e Make PowerAutomate.

## Requisitos

'''bash
pip install requests
'''

## Classes disponíveis

### Outlook

Responsável pelo envio de e-mails utilizando Microsoft Graph.

#### Exemplo

```python
from microsoft import Outlook

outlook = Outlook(
    client_id=CLIENT_ID,
    tenant_id=TENANT_ID,
    client_secret=CLIENT_SECRET,
    sender=usuario@dominio.com
)

outlook.send_mail(
    remitte="remitte@dominio.com",
    subject="Teste",
    body="Mensagem a enviar",
    attachments="C:\Windows..."
)
```

### MakePowerAutomate

Reponsável por disparar fluxos do Make Power Automate

#### Exemplo

```python
from microsoft import MakePowerAutomate

flow = MakePowerAutomate(FLOW_URL)

payload = {
    "group": "TI",
    "mensagem": "Servidor reiniciado."
}

flow.run_powerautomate_flow(payload)
```

## Estrutura do payload

| Campo | Tipo | Descrição |
|--------|------|-----------|
| group | string | Grupo do Teams |
| mensagem | string | Mensagem enviada |

## Observações

- O fluxo do Make Power Automate deve possuir o gatilho **When an HTTP request is received**.
- O payload deve seguir o esquema configurado no fluxo.
