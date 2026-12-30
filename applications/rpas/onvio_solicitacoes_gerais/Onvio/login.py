
from libraries.browser_manager.chrome_ import Chrome_Manager


class Onvio:
    def __init__(self, user_email=None, user_password=None, browser=None):
        if None in (user_email, user_password, browser):
            raise ValueError(
                "É necessário declarar as credenciais de entrada "
                "do usuário do Onvio e o navegador."
            )

        self.email = user_email
        self.password = user_password
        self.browser = browser

    def login(self):
        try:
            # Inicia o processo de autenticação.
            self.browser.button_click(
                '//*[@id="trauth-continue-signin-btn"]'
            )

            # Preenche o e-mail.
            self.browser.get_entry(
                '//*[@id="username"]',
                self.email
            )
            self.browser.send_key(
                '//*[@id="username"]'
            )

            # Preenche a senha.
            self.browser.get_entry(
                '//*[@id="password"]',
                self.password
            )
            self.browser.send_key(
                '//*[@id="password"]'
            )

            # Verifica se a autenticação de dois fatores foi solicitada.
            autenticacao_2fa = self.browser.await_element(
                xpath='//*[@id="root"]/div/div/div[2]/main/section/div',
                condition="visible",
                timeout=5
            )

            if autenticacao_2fa:
                raise RuntimeError(
                    "É necessário autenticar o acesso de dois fatores do Onvio. "
                    "Abra o Onvio, insira as credenciais e autentique seu acesso com código."
                )

            # Verifica se o painel principal foi carregado.
            confirm = self.browser.await_element(
                xpath='//*[@id="mainView"]/banking-staff-dashboard-wrapper/div[1]/mfe-loader/banking-staff-dashboard/div[1]/on-dashboard/div[1]/div[1]',
                condition="visible",
                timeout=30
            )

            if not confirm:
                raise RuntimeError(
                    "O painel do Onvio não foi carregado. "
                    "Verifique as credenciais e o acesso."
                )

            # Verifica se o cookie de autenticação existe.
            if not self.browser.locate_cookie("UDSLongToken"):
                raise RuntimeError(
                    "Token do Onvio não encontrado."
                )

            # Recupera o valor do token.
            token = self.browser.get_cookie_value("UDSLongToken")

            if not token:
                raise RuntimeError(
                    "O cookie UDSLongToken está vazio."
                )

            return f"UDSLongToken {token}"

        except Exception as e:
            print(f"Erro no login do Onvio: {e}")

            try:
                self.browser.close()
            except Exception:
                pass

            raise RuntimeError(
                f"Falha na autenticação do Onvio: {e}"
            ) from e
