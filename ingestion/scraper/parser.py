"""
ingestion/scraper/parser.py
────────────────────────────
Pure-parsing layer: converts raw HTML → Python dicts.
No I/O, no HTTP calls – easy to unit-test and to swap if the site changes.

If the site structure changes, fix ONLY this file.
"""

import re
import urllib.parse
import logging
from typing import Optional

from bs4 import BeautifulSoup

from ingestion.config.settings import BASE_URL

logger = logging.getLogger(__name__)

NA = "Not Available"


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _text(soup: BeautifulSoup, selector: str, default: str = NA) -> str:
    el = soup.select_one(selector)
    return el.get_text(strip=True) if el else default


# ── Listing page ──────────────────────────────────────────────────────────────

def parse_total_pages(html: str) -> int:
    """Read the max page number from the search results home page."""
    soup = _soup(html)
    pages = [
        int(a["data-page"])
        for a in soup.select("a.pagination_block[data-page]")
        if a.get("data-page", "").isdigit()
    ]
    return max(pages) if pages else 1


def parse_listing_page(html: str, page_number: int) -> list[dict]:
    """
    Return a list of stub dicts from one search-results page.
    Each stub contains only what the listing card exposes (+ detail_url).
    The caller fetches the detail page and merges via parse_detail_page().
    """
    soup = _soup(html)
    container = soup.find("div", id=f"internship_list_container_{page_number}")
    if not container:
        logger.warning("Container not found for page %d", page_number)
        return []

    stubs = []
    for card in container.find_all("div", class_="individual_internship"):
        href = card.get("data-href") or \
               (card.find("a", class_="job-title-href") or {}).get("href")
        if not href:
            continue
        stubs.append({
            "detail_url": urllib.parse.urljoin(BASE_URL, href)
        })
    return stubs


# ── Detail page ───────────────────────────────────────────────────────────────

def parse_detail_page(html: str, detail_url: str) -> dict:
    """
    Parse one internship detail page into a flat dict.
    All keys match FIELDS in settings.py (snake_case).
    Returns NA strings for anything missing – never raises.
    """
    soup = _soup(html)

    # ── Basic fields ──────────────────────────────────────────────────────────
    name      = _text(soup, "div.heading_4_5.profile")
    company   = _text(soup, "div.company_name")
    location  = _text(soup, "#location_names")
    start_dt  = _text(soup, "#start-date-first")
    stipend   = _text(soup, "span.stipend")
    applicants= _text(soup, "div.applications_message")

    # ── Apply By & Duration (from two-column table) ───────────────────────────
    rows     = soup.select(".internship_other_details_container .other_detail_item_row")
    apply_by = NA
    duration = NA
    if rows:
        bodies = rows[0].select("div.item_body")
        if len(bodies) > 1:
            duration = bodies[1].get_text(strip=True)
        if len(rows) > 1:
            bodies2 = rows[1].select("div.item_body")
            if len(bodies2) > 1:
                apply_by = bodies2[1].get_text(strip=True)

    # ── Number of Openings ────────────────────────────────────────────────────
    openings = NA
    h3 = soup.find("h3", string=re.compile(r"Number of openings", re.I))
    if h3:
        nxt = h3.find_next_sibling("div", class_="text-container")
        if nxt:
            openings = nxt.get_text(strip=True)

    # ── Website Link ──────────────────────────────────────────────────────────
    wlink   = soup.select_one("div.website_link a")
    website = wlink["href"].strip() if wlink and wlink.has_attr("href") else NA

    # ── About the Internship ──────────────────────────────────────────────────
    about = NA
    h2 = soup.find("h2", class_="about_heading")
    if h2:
        blk = h2.find_next_sibling("div", class_="text-container")
        if blk:
            about = blk.get_text("\n", strip=True)

    # ── Skills Required ───────────────────────────────────────────────────────
    skills_div = soup.select_one("div.round_tabs_container")
    skills = (
        ", ".join(s.get_text(strip=True) for s in skills_div.select("span.round_tabs"))
        if skills_div else NA
    )

    # ── Who Can Apply ─────────────────────────────────────────────────────────
    wca_div = soup.select_one("div.text-container.who_can_apply")
    who_can = (
        "\n".join(p.get_text(strip=True) for p in wca_div.find_all("p"))
        if wca_div else NA
    )

    # ── Activity on Internshala ───────────────────────────────────────────────
    acts     = soup.select("div.activity_container .activity .text")
    activity = " | ".join(a.get_text(strip=True) for a in acts) if acts else NA

    return {
        "name":                   name,
        "company_name":           company,
        "location":               location,
        "start_date":             start_dt,
        "apply_by":               apply_by,
        "stipend":                stipend,
        "applicants":             applicants,
        "duration":               duration,
        "number_of_openings":     openings,
        "website_link":           website,
        "about_the_internship":   about,
        "skills_required":        skills,
        "who_can_apply":          who_can,
        "activity_on_internshala":activity,
        "detail_url":             detail_url,
    }