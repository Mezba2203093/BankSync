"""Selenium UI tests: drive the real BankSync pages in a headless Chrome.

The app runs in a background thread on port 5001 with its own temporary
database, so your real bank.db is never touched. The ML model is replaced
with a fixed "Normal" answer here; it has its own tests in test_detectors.py.
"""
from werkzeug.serving import make_server
from selenium.webdriver.support.ui import Select, WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium import webdriver
import re
import threading

import pytest

pytest.importorskip("selenium")

BASE = "http://127.0.0.1:5001"


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    import database
    database.DB_NAME = str(tmp_path_factory.mktemp("db") / "ui_test.db")
    database.init_db()

    import ai_model
    import app as banksync
    original = ai_model.score_transaction
    ai_model.score_transaction = lambda *args, **kwargs: (0.0, "Normal", "ok")

    server = make_server("127.0.0.1", 5001, banksync.app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield BASE
    server.shutdown()
    ai_model.score_transaction = original


@pytest.fixture(scope="module")
def browser(live_server):
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    driver = webdriver.Chrome(options=options)
    driver.implicitly_wait(5)
    yield driver
    driver.quit()


def submit_and_read(browser):
    """Click the form's button and wait until the NEW page has loaded.

    Without the wait, Selenium can read the old page while the browser is
    still navigating, which raises StaleElementReferenceException.
    """
    old_body = browser.find_element(By.TAG_NAME, "body")
    browser.find_element(By.TAG_NAME, "button").click()
    WebDriverWait(browser, 10).until(EC.staleness_of(old_body))
    return browser.find_element(By.TAG_NAME, "body").text


def create_account(browser, name, email, deposit):
    browser.get(f"{BASE}/create_account")
    browser.find_element(By.NAME, "name").send_keys(name)
    browser.find_element(By.NAME, "email").send_keys(email)
    Select(browser.find_element(By.NAME, "account_type")
           ).select_by_value("Savings")
    deposit_box = browser.find_element(By.NAME, "initial_deposit")
    deposit_box.clear()
    deposit_box.send_keys(str(deposit))
    page = submit_and_read(browser)
    assert "Account Created Successfully" in page
    return int(re.search(r"Account ID:\s*(\d+)", page).group(1))


def transfer(browser, sender, receiver, amount):
    browser.get(f"{BASE}/transfer")
    browser.find_element(By.NAME, "sender_id").send_keys(str(sender))
    browser.find_element(By.NAME, "receiver_id").send_keys(str(receiver))
    browser.find_element(By.NAME, "amount").send_keys(str(amount))
    return submit_and_read(browser)


def balance_of(browser, account_id):
    browser.get(f"{BASE}/balance")
    browser.find_element(By.NAME, "account_id").send_keys(str(account_id))
    page = submit_and_read(browser)
    return float(re.search(r"Balance:\s*\$([\d.]+)", page).group(1))


def test_home_page_loads(browser):
    browser.get(BASE)
    assert browser.find_element(By.TAG_NAME, "body").text.strip() != ""


def test_create_account_shows_new_account_id(browser):
    account_id = create_account(browser, "Alice", "alice@test.com", 5000)
    assert account_id >= 1
    assert balance_of(browser, account_id) == 5000


def test_transfer_updates_both_balances(browser):
    a = create_account(browser, "Bob", "bob@test.com", 5000)
    b = create_account(browser, "Cara", "cara@test.com", 1000)

    page = transfer(browser, a, b, 1500)

    assert "Transfer Successful" in page
    assert balance_of(browser, a) == 3500
    assert balance_of(browser, b) == 2500


def test_transfer_more_than_balance_is_refused(browser):
    a = create_account(browser, "Dan", "dan@test.com", 100)
    b = create_account(browser, "Eve", "eve@test.com", 100)

    page = transfer(browser, a, b, 999)

    assert "Insufficient balance" in page
    assert balance_of(browser, a) == 100
    assert balance_of(browser, b) == 100
