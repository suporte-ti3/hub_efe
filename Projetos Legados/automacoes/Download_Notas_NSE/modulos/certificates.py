from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.hazmat.primitives import hashes
from cryptography.x509.oid import NameOID
import re


REGEX_DOC = r"\d{14}|\d{11}"


def get_oid(certificate, oid):
    try:
        atributos = certificate.subject.get_attributes_for_oid(oid)
        if atributos:
            return atributos[0].value
    except Exception:
        pass

    return None


def get_oids(certificate, oid):
    try:
        return [atributo.value for atributo in certificate.subject.get_attributes_for_oid(oid)]
    except Exception:
        return []


def digit_remover(valor):
    return re.sub(r"\D", "", str(valor or ""))


def remover_duplicados(lista):
    resultado = []

    for item in lista:
        item = digit_remover(item)

        if len(item) in (11, 14) and item not in resultado:
            resultado.append(item)

    return resultado


def extrair_cn(certificate):
    cn = get_oid(certificate, NameOID.COMMON_NAME)

    if cn:
        return cn

    match = re.search(r"CN=([^,>]+)", str(certificate))
    return match.group(1).strip() if match else None


def extrair_documento_principal(common_name):
    """
    Extrai o documento que está no final do CN.

    Exemplos:
    MAIRA JUNQUEIRA MARIANO DE OLIVEIRA:27375585814
    SS TECNOLOGIA INDUSTRIAL E COMERCIO LTDA:11868259000175
    """

    if not common_name:
        return None

    match = re.search(rf":({REGEX_DOC})$", str(common_name).strip())
    return match.group(1) if match else None


def extrair_documentos_ou(certificate):
    """
    Extrai CPFs/CNPJs que aparecem nos campos OU.
    """

    documentos = []

    for ou in get_oids(certificate, NameOID.ORGANIZATIONAL_UNIT_NAME):
        documentos.extend(re.findall(REGEX_DOC, str(ou)))

    return remover_duplicados(documentos)


def extrair_documentos_subject(certificate):
    """
    Extrai CPFs/CNPJs do subject completo.

    Uso como fallback para não perder documentos que não vieram
    nem no CN nem no OU.
    """

    subject = certificate.subject.rfc4514_string()
    return remover_duplicados(re.findall(REGEX_DOC, subject))


def check_certificate(path, password):
    message_error = None

    if password is None:
        return None, "Senha não informada, impossível ler o certificado."

    if not isinstance(password, str):
        password = str(password)

    try:
        with open(path, "rb") as arquivo:
            conteudo = arquivo.read()

        private_key, certificate, additional_certificates = pkcs12.load_key_and_certificates(
            conteudo,
            password.encode("utf-8")
        )

        if certificate is None:
            return None, message_error

        common_name = extrair_cn(certificate)
        documento_principal = extrair_documento_principal(common_name)

        documentos_ou = extrair_documentos_ou(certificate)
        documentos_subject = extrair_documentos_subject(certificate)

        documentos = remover_duplicados(
            [documento_principal] + documentos_ou + documentos_subject
        )

        cpf_number = None
        cnpj_number = None

        if documento_principal:
            if len(documento_principal) == 11:
                cpf_number = documento_principal

            elif len(documento_principal) == 14:
                cnpj_number = documento_principal

        # Compatibilidade:
        # se o documento principal for CPF, ainda pode existir CNPJ no OU.
        if not cnpj_number:
            for doc in documentos:
                if len(doc) == 14:
                    cnpj_number = doc
                    break

        # Compatibilidade:
        # se o documento principal for CNPJ, ainda pode existir CPF no subject.
        if not cpf_number:
            for doc in documentos:
                if len(doc) == 11:
                    cpf_number = doc
                    break

        tipo_certificado = None

        if documento_principal:
            if len(documento_principal) == 11:
                tipo_certificado = "PF"
            elif len(documento_principal) == 14:
                tipo_certificado = "PJ"

        name = re.sub(r":\d{11,14}$", "", str(common_name or "")).strip() or None

        thumbprint = certificate.fingerprint(hashes.SHA1()).hex().upper()
        end_date = certificate.not_valid_after_utc.replace(tzinfo=None)

        data = {
            "Nome": name,

            # Chaves antigas, para não quebrar o restante do projeto.
            "Cnpj": cnpj_number,
            "Cpf": cpf_number,

            # Documento que está no CN.
            "DocumentoPrincipal": documento_principal,
            "TipoCertificado": tipo_certificado,

            # Documentos auxiliares.
            "DocumentosOU": documentos_ou,

            # Lista final usada para comparar com prestador/tomador.
            "Documentos": documentos,

            "Thumbprint": thumbprint,
            "Data_Validade": end_date,
            "Data_Validade_Formatada": end_date.strftime("%d/%m/%Y %H:%M:%S"),
        }

        return data, message_error

    except FileNotFoundError:
        return None, "Arquivo não encontrado no caminho especificado."

    except Exception as e:
        return None, f"Erro ({type(e).__name__}): {str(e)}"


if __name__ == "__main__":
    caminho_cert = r"Z:\Comum\Clientes\EMPRESA_EXEMPLO\CERTIFICADOS\certificado_teste.pfx"

    data, erro = check_certificate(caminho_cert, str("Senha"))

    if erro:
        print(erro)
    else:
        for chave, valor in data.items():
            print(f"{chave}: {valor}\n")
