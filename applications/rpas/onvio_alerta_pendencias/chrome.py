from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By

def start_chrome(URL, destination, chrome_options):
    """
    start_chrome
    ============
    **Description:** Open a Chrome instance\n
    **Parâmetros:** URL, browser_options(Chrome)\n
    **Retornos:** driver, wait\n
    **Ex:** start_chrome(URL="https://www.google.com/", browser_options)
    """

    driver = webdriver.Chrome(options=chrome_options)

    # Permitir downloads no modo headless
    driver.execute_cdp_cmd(
        "Page.setDownloadBehavior",
        {"behavior": "allow", "downloadPath": destination}
    )

    driver.get(URL)

    wait = WebDriverWait(driver, 60)
    return driver, wait

def login_onvio(email, password, wait):
    """
    Login
    =====
    **Description:** Performs automatic login to the Onvio platform.\n
    **Args:** login_email, login_password, time_limit_waiting_content\n
    **Returns:** Empty\n
    **Ex:** login("my_index@gmail.com.br", "a1b2c3d4", wait)\n
    **Attention:** This function must be executed with a helper function for web service initialization.
    """
    btn_login = wait.until(
        EC.element_to_be_clickable((By.XPATH, '//*[@id="trauth-continue-signin-btn"]'))
    )
    btn_login.click()

    email_login = wait.until(
        EC.visibility_of_element_located((By.XPATH, '//*[@id="username"]'))
    )
    email_login.clear()
    email_login.send_keys(email)
    email_login.send_keys(Keys.ENTER)

    senha_login = wait.until(
        EC.visibility_of_element_located((By.XPATH, '//*[@id="password"]'))
    )
    senha_login.clear()
    senha_login.send_keys(password)
    senha_login.send_keys(Keys.ENTER)

def acquire_token(driver, wait):
    uds_token = None
    def wait_for_cookie(driver, name, timeout=10):
        WebDriverWait(driver, timeout).until(
            lambda d: any(c['name'] == name for c in d.get_cookies())
        )

    lbl_title = wait.until(
        EC.visibility_of_element_located((By.XPATH, '//*[@id="custom-header"]/div[5]/div/main/app-general-request-container/div/app-general-request-list/div/div[1]/h1'))
    )

    wait_for_cookie(driver, name='UDSLongToken', timeout=30)

    if lbl_title:
        try:
            cookies = driver.get_cookies()
            uds_token = next((c for c in cookies if c['name'] == 'UDSLongToken'), None)
            if uds_token:
                uds_token = str(uds_token['value'])
                return uds_token
        except Exception as e:
            print(e)
            return uds_token

    driver.quit()
    raise Exception("UDSLongToken não encontrado")

def complete_login(url, destination, options, email, password):
    driver, wait = start_chrome(URL=url, destination=destination, chrome_options=options)
    login_onvio(email, password, wait)
    token = acquire_token(driver, wait)
    return token