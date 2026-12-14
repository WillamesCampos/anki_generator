from app.generator import CARD_MODEL_FIELDS, CARD_MODEL_TEMPLATE


def test_anki_model_uses_english_field_names_with_portuguese_labels():
    assert [field["name"] for field in CARD_MODEL_FIELDS] == [
        "Front",
        "Back",
        "FrontDescription",
        "BackDescription",
        "Notes",
        "Audio",
    ]

    template = CARD_MODEL_TEMPLATE[0]
    qfmt, afmt = template["qfmt"], template["afmt"]

    # Card front (qfmt): Front + audio + the FRONT description — never the back
    # description, which would reveal the answer too early (a real bug found
    # testing in Anki desktop: both descriptions showed up only on the back).
    assert "{{Front}}" in qfmt
    assert "{{Audio}}" in qfmt
    assert "{{FrontDescription}}" in qfmt
    assert "<b>Front description:</b>" in qfmt
    assert "{{BackDescription}}" not in qfmt
    assert "{{Back}}" not in qfmt

    # Card back (afmt): Back + the BACK description + notes — never the front
    # description, which was already shown.
    assert "{{Back}}" in afmt
    assert "{{BackDescription}}" in afmt
    assert "<b>Back description:</b>" in afmt
    assert "<b>Back:</b>" in afmt
    assert "{{FrontDescription}}" not in afmt
