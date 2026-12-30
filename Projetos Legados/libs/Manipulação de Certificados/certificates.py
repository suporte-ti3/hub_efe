from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.hazmat.primitives import hashes
from cryptography.x509.oid import NameOID
import re
import warnings

def get_oid(certificate, oid):
    try:
        atributtes = certificate.subject.get_attributes_for_oid(oid)
        if atributtes and len(atributtes) > 0:
            return atributtes[0].value
        return None
    except Exception:
        return None

def check_certificate(path, password):
    message_error = None
    
    if password is not None:
        if not isinstance(password, str):
            password = str(password)
        
        try:
            with open(path, "rb") as arquivo:
                conteudo = arquivo.read()

            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=UserWarning, message="PKCS#12 bundle could not be parsed as DER")
                private_key, certificate, additional_certificates = pkcs12.load_key_and_certificates(
                    conteudo, password.encode('utf-8')
                )

            if certificate is not None:
                common_name = re.search(r'CN=([^,]+)', str(certificate))
                cnpj = re.search(r'\d{14}', str(certificate))
                if common_name:
                    name = common_name.group(1)
                    name = re.sub(r':\d{14}$', '', name)
                else:
                    name = None

                if cnpj:
                    cnpj_number = cnpj.group()
                    cnpj = f'{cnpj_number[0:2]}.{cnpj_number[2:5]}.{cnpj_number[5:8]}/{cnpj_number[8:12]}-{cnpj_number[12:14]}'
                else:
                    cnpj = None
                    cnpj_number = None

                thumbprint = certificate.fingerprint(hashes.SHA1()).hex().upper()
                end_date = certificate.not_valid_after_utc
                end_date = end_date.replace(tzinfo=None)
                country = get_oid(certificate, NameOID.COMMON_NAME)
                city = get_oid(certificate, NameOID.LOCALITY_NAME)
                uf = get_oid(certificate, NameOID.STATE_OR_PROVINCE_NAME)

                data = {
                    "certificate": certificate,
                    "private_key": private_key,
                    "name": name,
                    "cnpj_number": cnpj_number,
                    "cnpj": cnpj,
                    "thumbprint": thumbprint,
                    "not_valid_after": end_date,
                    "country": country,
                    "uf": uf,
                    "city": city
                }

                return data, message_error
            else:
                return None, message_error

        except FileNotFoundError:
            message_error = "Arquivo não encontrado no caminho específicado."
            return None, message_error
        
        except Exception as e:
            message_error = f"Erro ({type(e).__name__}): {str(e)}"
            return None, message_error
    else:
        message_error = "Senha não informada, impossível ler o certificado."
        return None, message_error

data, erro = check_certificate("C:\Documentos\JVA_COMERCIO_E_ASSISTENCIA_TECNICA_DE_MAQUINAS_E_06100384000281_1781004266894398100.pfx", '1234')