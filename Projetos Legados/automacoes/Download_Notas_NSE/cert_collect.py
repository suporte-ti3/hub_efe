import os

BASE_URL=r"Z:\Comum\Clientes"

class Empresas():
    def __init__(self):
        self.pastas_de_clientes, self.contador_de_pastas = self.get_pastasDEclientes(self.get__PastasEMclientes())
        self.caminhos_certificados, self.nomes, self.clientes_sem_pasta_certificado = self.get_certificados_path(self.pastas_de_clientes)

    def get__PastasEMclientes(self):
        pastas_emclientes = [n for n in os.listdir(BASE_URL) if not n.startswith(".")]
        return pastas_emclientes
    
    def get_pastasDEclientes(self, pastas_emclientes ):
        contador_de_pastas_de_clientes = 0
        pastas_declientes = []
        for cliente in (pastas_emclientes):
            if cliente[:4] in ["01 -","02 -", "03 -", "04 -"]:  
                continue
            clientepath = os.path.join(BASE_URL,cliente)
            if not os.path.isdir(clientepath):
                continue  
            pastas_declientes.append(clientepath)
            contador_de_pastas_de_clientes += 1
        return pastas_declientes, contador_de_pastas_de_clientes
        
    def get_certificados_path(self, pastas_clientes):
        certificados_na_pasta = {}
        # A procuração da EFE permite consultar também clientes que não
        # possuem certificado próprio. Por isso o inventário da interface é
        # composto por todas as pastas de clientes, e não apenas pelas que
        # contêm um A1.
        nomes_clientes = [os.path.basename(cliente) for cliente in pastas_clientes]
        clientes_sem_pasta_certificado = []

        for cliente in pastas_clientes:
            itens_cliente = os.listdir(cliente)

            if "CERTIFICADOS" not in [n.upper() for n in itens_cliente]:
                clientes_sem_pasta_certificado.append(cliente)
                continue

            nome_pasta_certificados = next(
                n for n in itens_cliente if n.upper() == "CERTIFICADOS"
            )
            certificate_folder_path = os.path.join(cliente, nome_pasta_certificados)

            certificados = []

            for arquivo in os.listdir(certificate_folder_path):
                if arquivo.startswith("."):
                    continue

                certificate_path = os.path.join(certificate_folder_path, arquivo)

                if not os.path.isfile(certificate_path):
                    continue

                if certificate_path.lower().endswith(".pfx") or certificate_path.lower().endswith(".p12"):
                    certificados.append(certificate_path)

            if certificados:
                nome_cliente = os.path.basename(cliente)
                certificados_na_pasta[nome_cliente] = {
                    "Certificados": certificados
                }

        return certificados_na_pasta, nomes_clientes, clientes_sem_pasta_certificado
if __name__ == "__main__":
    empresas = Empresas()
    print(len(empresas.caminhos_certificados))
    print(empresas.contador_de_pastas)
    print(len(empresas.nomes))



