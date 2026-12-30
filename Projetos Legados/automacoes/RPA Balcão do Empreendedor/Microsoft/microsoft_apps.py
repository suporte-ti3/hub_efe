import requests
import base64
import os

class Outlook:
    def __init__(self, client_id, tenant_id, client_secret, sender):
        self.client_id = client_id
        self.tenant_id = tenant_id
        self.client_secret = client_secret
        self.sender = sender
        self.token = self.get_token()

    def get_token(self):
        url = f'https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token'
        payload = {
            "client_id": self.client_id,
            'client_secret': self.client_secret,
            "grant_type": "client_credentials",
            "scope": "https://graph.microsoft.com/.default"
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded"
        }
        response = requests.post(url, data=payload, headers=headers, timeout=(10, 30))
        if not response.ok:
            raise RuntimeError(f"Falha na autenticação Microsoft Graph (HTTP {response.status_code}).")

        token = response.json().get("access_token")
        if not token:
            raise RuntimeError("Microsoft Graph não retornou um token de acesso.")
        return token

    def send_mail(self, remittee, subject, body, attachments=None):
        graph_attachments = []
        if attachments:
            for path in attachments:
                if isinstance(path, tuple):
                    name, data = path
                else:
                    name = os.path.basename(path)
                    with open(path, "rb") as file:
                        data = file.read()
                graph_attachments.append({
                    "@odata.type": "#microsoft.graph.fileAttachment",
                    "name": name,
                    "contentBytes": base64.b64encode(data).decode("utf-8")
                })

        endpoint = f'https://graph.microsoft.com/v1.0/users/{self.sender}/sendMail'
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }

        email_message = {
            "message": {
                "subject": subject,
                "body": {
                    "contentType": "Text",
                    "content": body
                },
                "toRecipients": [{"emailAddress": {"address": address}} for address in ([remittee] if isinstance(remittee, str) else remittee)],
                "attachments": graph_attachments
            },
            "saveToSentItems": True
        }

        response = requests.post(endpoint, headers=headers, json=email_message, timeout=(10, 60))

        if response.status_code == 202:
            return True
        raise RuntimeError(f"Falha no envio pelo Microsoft Graph (HTTP {response.status_code}).")

class MakePowerAutomate:
    def __init__(self, url, payload):
        self.url = url
        self.payload = payload

    def run_powerautomate_flow(self):
        response = requests.post(self.url, json=self.payload)
        if response.status_code == 201 or response.status_code == 202:
            print("Fluxo acionado com sucesso!")
            return True
        else:
            print("Falha ao acionar fluxo do PowerAutomate.")
            return False