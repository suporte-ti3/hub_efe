import requests

class Sharepoint:
    def __init__(self, tenant_id, client_id, client_secret, site):
        if None in (tenant_id, client_id, client_secret, site):
            raise

        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.site = site
        self.token = self.get_token()
        self.headers = {"Authorization": f"Bearer {self.token}"}
        self.site_id = self.to_site()
        self.drive_id = self.get_drive()

    def get_token(self):
        """
        Get Token
        =====
        **Description:** The function retrieves the access token to access Microsoft services.\n
        **Args:** Empty\n
        **Returns:** "access token"\n
        """
        url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "client_credentials",
            "scope": "https://graph.microsoft.com/.default"
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded"
        }
        response = requests.post(url, data=payload, headers=headers)
        try:
            response.raise_for_status()
            return response.json()["access_token"]
        except requests.HTTPError:
            print("Erro ao capturar token para acessar o sharepoint.")
            return None

    # Obter id do site
    def to_site(self):
        site_response = requests.get(self.site, headers=self.headers)
        site_response.raise_for_status()
        site_id = site_response.json()["id"]
        return site_id

    # Obter drive
    def get_drive(self):
        drive_url = f"https://graph.microsoft.com/v1.0/sites/{self.site_id}/drive"
        drive_response = requests.get(drive_url, headers=self.headers)
        drive_response.raise_for_status()
        drive_id = drive_response.json()["id"]
        return drive_id

    def list_files(self, folder=None):
        folder_url = f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}/root/children"
        if folder is not None:
            folder_url = f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}/root:/{folder}:/children"
        files_response = requests.get(folder_url, headers=self.headers)
        files_response.raise_for_status()
        arquivos = files_response.json().get("value", [])
        return arquivos

    def list_drives(self):
        url = f"https://graph.microsoft.com/v1.0/sites/{self.site_id}/drives"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json().get("value", [])


    def get_folder_ID(self, folder_name):
        """Obtém o ID de uma pasta pelo nome"""
        # Buscar a pasta na raiz do drive
        root_url = f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}/root/children"
        response = requests.get(root_url, headers=self.headers)
        response.raise_for_status()
        
        for item in response.json().get("value", []):
            if item['name'] == folder_name and 'folder' in item:
                return item['id']
        
        return None

    def delete_files(self, file_name, folder_id):
        """Deleta arquivos de uma pasta usando o ID da pasta"""
        
        # Listar arquivos da pasta pelo ID
        folder_url = f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}/items/{folder_id}/children"
        response = requests.get(folder_url, headers=self.headers)
        response.raise_for_status()
        arquivos = response.json().get("value", [])
        
        for item in arquivos:
            name = item["name"]
            item_id = item["id"]
            
            if file_name.lower() in name.lower():
                delete_url = f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}/items/{item_id}"
                delete_response = requests.delete(delete_url, headers=self.headers)
                delete_response.raise_for_status()
                print(f"    Arquivo apagado: {name}")

    def send_files(self, file, name_file, folder_id):
        """Upload para uma pasta específica usando o ID da pasta"""
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        }
        
        # Usar o ID da pasta em vez do caminho
        upload_path = f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}/items/{folder_id}:/{name_file}:/content"
        
        with open(file, "rb") as f:
            response = requests.put(upload_path, headers=headers, data=f.read())
        
        if response.status_code in [200, 201]:
            print(f"    Arquivo enviado: {name_file}")
        else:
            print(f"Erro {response.status_code}: {response.text}")
            response.raise_for_status()

    def sync_folder(self, local_folder, file_list, folder_name=None):
        """
        Sincroniza uma pasta do SharePoint com arquivos locais.
        
        Args:
            local_folder: Caminho da pasta local com os arquivos
            file_list: Lista de nomes de arquivos a sincronizar
            folder_name: Nome da pasta no SharePoint
        """

        if folder_name is None:
            raise ValueError("É necessário informar o nome da pasta no SharePoint.")
        
        folder_id = self.get_folder_ID(folder_name)
        if not folder_id:
            raise Exception(f"Pasta '{folder_name}' não encontrada no SharePoint.")
        
        print("Deletando arquivos antigos...")
        for file_name in file_list:
            self.delete_files(file_name, folder_id)
        
        print("\nEnviando novos arquivos...")
        for file_name in file_list:
            local_path = f"{local_folder}\\{file_name}"
            self.send_files(local_path, file_name, folder_id)
