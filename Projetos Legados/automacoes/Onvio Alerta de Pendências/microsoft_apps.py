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
        response = requests.post(url, data=payload, headers=headers)
        if not response.ok:
            print("Status:", response.status_code)
            print("Resposta:", response.text)
            return None

        return response.json()["access_token"]

    def send_mail(self, remittee, subject, body, attachments=None):
        graph_attachments = []
        if attachments:
            for path in attachments:
                with open(path, "rb") as file:
                    graph_attachments.append({
                        "@odata.type": "#microsoft.graph.fileAttachment",
                        "name": os.path.basename(path),
                        "contentBytes": base64.b64encode(file.read()).decode("utf-8")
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
                "toRecipients": [
                    {
                        "emailAddress": {
                            "address": remittee
                        }
                    }
                ],
                "attachments": graph_attachments
            },
            "saveToSentItems": 'true'
        }

        response = requests.post(endpoint, headers=headers, json=email_message)

        if response.status_code == 202:
            print("Enviado com sucesso")
        else:
            print(f"Falha ao enviar email. Status: {response.status_code}")

class MakePowerAutomate:
    def __init__(self, url):
        self.url = url

    def run_powerautomate_flow(self, payload):
        response = requests.post(self.url, json=payload)
        if response.status_code in (200, 201, 202):
            print("Fluxo acionado com sucesso!")
        else:
            print(f"Falha ao acionar fluxo do PowerAutomate. Reposta: {response.status_code}")
            print(response.text)