"""Browser end-to-end tests: the real dashboard against the real API.

Skipped unless E2E=1, because they need both servers running and the dev
database seeded with the local demo accounts (scripts.create_user --demo):

    $env:E2E = "1"; python -m pytest tests/e2e -v

Uses the Microsoft Edge already installed on Windows (Playwright channel "msedge");
set E2E_BROWSER_CHANNEL=chrome to use Google Chrome instead.
"""
import os

import pytest

if os.getenv("E2E") != "1":
    pytest.skip("set E2E=1 to run browser tests", allow_module_level=True)

from playwright.sync_api import expect, sync_playwright  # noqa: E402

from scripts.create_user import DEFAULT_DEMO_PASSWORD  # noqa: E402

WEB = os.getenv("E2E_WEB_URL", "http://localhost:3000")
CHANNEL = os.getenv("E2E_BROWSER_CHANNEL", "msedge")


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(channel=CHANNEL)
        yield b
        b.close()


@pytest.fixture
def page(browser):
    ctx = browser.new_context(viewport={"width": 1360, "height": 900})
    pg = ctx.new_page()
    yield pg
    ctx.close()


def sign_in(page, role):
    page.goto(f"{WEB}/login")
    page.fill("input[type=email]", f"{role}@vqe.local")
    page.fill("input[type=password]", os.getenv("DEMO_PASSWORD") or DEFAULT_DEMO_PASSWORD)
    page.click("button:has-text('Login')")
    expect(page.get_by_text("Logout")).to_be_visible()


def test_protected_page_redirects_to_login(page):
    page.goto(f"{WEB}/vendors")
    expect(page).to_have_url(f"{WEB}/login")


def test_wrong_password_is_shown(page):
    page.goto(f"{WEB}/login")
    page.fill("input[type=email]", "sales@vqe.local")
    page.fill("input[type=password]", "definitely-wrong")
    page.click("button:has-text('Login')")
    expect(page.get_by_text("Incorrect email or password")).to_be_visible()


def test_dashboard_loads_live_data(page):
    sign_in(page, "procurement")
    expect(page.get_by_text("Recommended vendor")).to_be_visible()
    expect(page.get_by_text("Total Vendors")).to_be_visible()


def test_ranking_profile_changes_the_order(page):
    sign_in(page, "procurement")
    page.goto(f"{WEB}/rankings")
    first = page.locator("tbody tr").first.locator("td").nth(2)
    expect(first).not_to_be_empty()
    balanced = first.inner_text()
    page.click("button:has-text('Urgent delivery')")
    expect(first).not_to_have_text(balanced, timeout=10_000)


def test_sales_role_is_read_only(page):
    sign_in(page, "sales")
    page.goto(f"{WEB}/vendors")
    expect(page.locator("tbody tr").first).to_be_visible()
    expect(page.get_by_text("+ Add Vendor")).to_have_count(0)
    expect(page.get_by_text("AI PDF Extraction")).to_have_count(0)


def test_logout_returns_to_login(page):
    sign_in(page, "admin")
    page.click("text=Logout")
    expect(page).to_have_url(f"{WEB}/login")
    page.goto(f"{WEB}/rfqs")
    expect(page).to_have_url(f"{WEB}/login")
