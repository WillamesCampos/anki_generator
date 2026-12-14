"""Generic PDF: `POST /document-generator/v1/documents/pdf` takes a title +
typed sections and returns a PDF. A standalone capability with no Django
consumer yet (it will back the weekly report)."""

import io

import pytest
from pypdf import PdfReader

from tests.conftest import make_service_token

PDF_PATH = "/document-generator/v1/documents/pdf"

REPORT = {
    "title": "Weekly study report",
    "subtitle": "September 14–20, 2026",
    "sections": [
        {"type": "heading", "text": "Week summary", "level": 1},
        {"type": "paragraph", "text": "You reviewed 214 cards over 5 study days."},
        {"type": "heading", "text": "Performance by deck", "level": 2},
        {
            "type": "table",
            "columns": ["Deck", "Reviews", "Correct"],
            "rows": [
                ["English — Phrasal verbs", "128", "81%"],
                ["English — Vocabulary", "86", "73%"],
            ],
        },
        {
            "type": "bar_chart",
            "categories": ["Again", "Hard", "Good", "Easy"],
            "series": [{"name": "Reviews", "values": [47, 38, 92, 37]}],
        },
        {"type": "bullet_list", "items": ["Daily goal met on 4 of 7 days", "Most studied deck: Phrasal verbs"]},
    ],
}


def post(client, payload, token=None):
    token = token or make_service_token()
    return client.post(PDF_PATH, json=payload, headers={"Authorization": f"Bearer {token}"})


def pdf_text(response) -> str:
    reader = PdfReader(io.BytesIO(response.content))
    return "\n".join(page.extract_text() for page in reader.pages)


def page_count(response) -> int:
    return len(PdfReader(io.BytesIO(response.content)).pages)


# --- authentication --------------------------------------------------------------


def test_request_without_a_service_token_is_rejected(client, tts_calls):
    response = client.post(PDF_PATH, json=REPORT)

    assert response.status_code == 401
    assert b"%PDF" not in response.content


def test_request_with_a_wrong_secret_is_rejected(client):
    assert post(client, REPORT, token=make_service_token(secret="wrong")).status_code == 401


def test_authenticated_request_returns_a_pdf(client):
    response = post(client, REPORT)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


# --- content -------------------------------------------------------------------


def test_every_section_type_reaches_the_document(client):
    text = pdf_text(post(client, REPORT))

    assert "Weekly study report" in text
    assert "September 14–20, 2026" in text
    assert "Week summary" in text
    assert "You reviewed 214 cards over 5 study days." in text
    assert "Performance by deck" in text
    for cell in ["Deck", "Reviews", "Correct", "Phrasal verbs", "128", "81%", "Vocabulary", "73%"]:
        assert cell in text, cell
    for category in ["Again", "Hard", "Good", "Easy"]:  # chart labels
        assert category in text, category
    assert "Daily goal met on 4 of 7 days" in text
    assert "Most studied deck" in text


def test_text_with_markup_characters_is_shown_literally_not_interpreted(client):
    payload = {
        "title": "A & B <script>",
        "sections": [{"type": "paragraph", "text": "5 < 7 & <b>not bold</b>"}],
    }

    text = pdf_text(post(client, payload))

    assert "A & B <script>" in text
    assert "5 < 7 & <b>not bold</b>" in text


def test_minimal_document_with_only_a_title_is_valid(client):
    response = post(client, {"title": "Title only", "sections": []})

    assert response.status_code == 200
    assert "Title only" in pdf_text(response)


def test_long_content_flows_onto_more_than_one_page(client):
    payload = {
        "title": "Long",
        "sections": [{"type": "paragraph", "text": "a line of content " * 40} for _ in range(40)],
    }

    assert page_count(post(client, payload)) >= 2


def test_a_large_table_paginates_instead_of_failing(client):
    payload = {
        "title": "Large table",
        "sections": [
            {
                "type": "table",
                "columns": ["N", "Value"],
                "rows": [[str(i), f"value {i}"] for i in range(150)],
            }
        ],
    }

    response = post(client, payload)

    assert response.status_code == 200
    assert page_count(response) >= 2
    assert "value 149" in pdf_text(response)


def test_bar_chart_with_several_series_renders(client):
    payload = {
        "title": "Comparison",
        "sections": [
            {
                "type": "bar_chart",
                "title": "This week vs. last week",
                "categories": ["Mon", "Tue", "Wed"],
                "series": [
                    {"name": "Current", "values": [10, 20, 15]},
                    {"name": "Previous", "values": [8, 12, 30]},
                ],
            }
        ],
    }

    text = pdf_text(post(client, payload))

    assert "This week vs. last week" in text
    for label in ["Mon", "Tue", "Wed", "Current", "Previous"]:
        assert label in text, label


# --- contract validation ------------------------------------------------------


@pytest.mark.parametrize(
    "bad_section",
    [
        {"type": "video", "url": "http://x"},  # unknown type
        {"type": "paragraph"},  # no text
        {"type": "table", "columns": ["A", "B"], "rows": [["only one cell"]]},  # short row
        {"type": "table", "columns": [], "rows": []},  # no columns
        {"type": "bar_chart", "categories": ["a", "b"], "series": [{"name": "s", "values": [1]}]},  # values != categories
        {"type": "bar_chart", "categories": [], "series": []},
        {"type": "bullet_list", "items": []},
        {"type": "heading", "text": "x", "level": 9},
    ],
)
def test_invalid_sections_are_rejected_with_422(client, bad_section):
    response = post(client, {"title": "T", "sections": [bad_section]})

    assert response.status_code == 422


def test_document_without_a_title_is_rejected(client):
    assert post(client, {"sections": []}).status_code == 422


def test_too_many_sections_are_rejected(client):
    payload = {"title": "T", "sections": [{"type": "paragraph", "text": "x"}] * 501}

    assert post(client, payload).status_code == 422


def test_oversized_table_is_rejected(client):
    payload = {
        "title": "T",
        "sections": [{"type": "table", "columns": ["A"], "rows": [["x"]] * 2001}],
    }

    assert post(client, payload).status_code == 422
