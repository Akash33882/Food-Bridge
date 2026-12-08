"""Run against a fresh, seeded local build with FOODBRIDGE_TEST_URL set."""

import os
from datetime import datetime, timedelta

import pytest
from playwright.sync_api import expect, sync_playwright

BASE = os.getenv("FOODBRIDGE_TEST_URL")
pytestmark = pytest.mark.skipif(not BASE, reason="Set FOODBRIDGE_TEST_URL for browser tests.")


def enter_demo(page, role):
    page.goto(BASE + "/login")
    page.get_by_role("button", name=f"{role} demo").click()
    expect(page.get_by_text("Demo data")).to_be_visible()


def confirm(page, action):
    page.get_by_role("button", name=action, exact=True).click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="Confirm", exact=True).click()
    expect(dialog).not_to_be_visible()


def test_responsive_full_workflow():
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=os.getenv("FOODBRIDGE_CHROMIUM") or None, args=["--no-sandbox"])
        context = browser.new_context(viewport={"width":1440, "height":1000})
        donor = context.new_page()
        errors = []
        donor.on("pageerror", lambda error: errors.append(str(error)))
        donor.goto(BASE)
        expect(donor.get_by_role("heading", name="Good food deserves a second chance.")).to_be_visible()
        expect(donor.get_by_role("img", name="Two volunteers", exact=False)).to_be_visible()
        donor.get_by_role("link", name="Donate food", exact=True).click()
        expect(donor.get_by_role("heading", name="Create an account")).to_be_visible()
        enter_demo(donor, "Donor")
        donor.get_by_role("link", name="Create donation", exact=True).first.click()
        title = "Browser test vegetable trays " + datetime.now().strftime("%H%M%S")
        donor.get_by_label("Food name").fill(title)
        donor.get_by_label("Category").select_option("Produce")
        donor.get_by_label("Estimated servings").fill("19")
        donor.get_by_label("Food weight (kg)", exact=True).fill("5.2")
        donor.get_by_label("Description").fill("Sample mixed vegetable trays for testing.")
        donor.get_by_label("Exact pickup address").fill("Private browser test pickup")
        donor.get_by_label("Collection deadline").fill((datetime.now()+timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"))
        donor.get_by_role("button", name="Use sample Mysuru coordinates").click()
        donor.get_by_label("Storage conditions").fill("Covered storage")
        donor.get_by_label("Known allergens").fill("None declared")
        donor.get_by_text("The food is packaged securely").click()
        donor.get_by_text("I confirm these food handling").click()
        donor.get_by_role("button", name="Publish donation").click()
        expect(donor.get_by_role("heading", name=title)).to_be_visible()
        expect(donor.get_by_role("heading", name="Recommended NGOs")).to_be_visible()
        expect(donor.get_by_text("% match").first).to_be_visible()

        ngo = browser.new_page(viewport={"width":390,"height":844}, is_mobile=True, has_touch=True)
        ngo.on("pageerror", lambda error: errors.append(str(error)))
        enter_demo(ngo, "NGO")
        ngo.get_by_role("button", name="Open menu").click()
        ngo.get_by_role("navigation").get_by_role("link", name="Discover donations").click()
        ngo.get_by_role("button", name="Map", exact=True).click()
        expect(ngo.locator(".leaflet-container")).to_be_visible()
        expect(ngo.locator(".leaflet-interactive").first).to_be_visible()
        ngo.get_by_role("button", name="List", exact=True).click()
        ngo.get_by_role("link", name=f"View {title}", exact=True).click()
        expect(ngo.get_by_text("Private browser test pickup")).not_to_be_visible()
        confirm(ngo, "Accept donation")
        expect(ngo.get_by_text("Private browser test pickup")).to_be_visible()
        confirm(ngo, "Confirm pickup")
        expect(ngo.get_by_role("button", name="Confirm distribution")).to_be_visible()
        confirm(ngo, "Confirm distribution")
        expect(ngo.get_by_text("Completed", exact=True).first).to_be_visible()
        assert ngo.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        ngo.get_by_role("button", name="Open menu").click()
        ngo.get_by_role("link", name="Impact analytics").click()
        expect(ngo.get_by_label("Estimated servings redistributed by day")).to_be_visible()

        donor.reload()
        expect(donor.get_by_text("Completed", exact=True).first).to_be_visible()
        admin = browser.new_page()
        admin.on("pageerror", lambda error: errors.append(str(error)))
        enter_demo(admin, "Admin")
        admin.get_by_role("link", name="Review NGOs").click()
        expect(admin.get_by_role("heading", name="NGO verification")).to_be_visible()
        pending = admin.locator(".record").filter(has_text="Chamundi Community Care")
        pending.get_by_role("button", name="Approve").click()
        admin.get_by_role("dialog").get_by_role("button", name="Confirm", exact=True).click()
        expect(pending.get_by_text("Approved", exact=True)).to_be_visible()
        assert errors == []
        browser.close()
