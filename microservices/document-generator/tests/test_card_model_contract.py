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

    # Frente do card (qfmt): Front + áudio + a descrição da FRENTE — nunca a
    # descrição do verso, que revelaria a resposta antes da hora (bug real
    # encontrado testando a Sprint 11 no Anki desktop: as duas descrições
    # apareciam só no verso).
    assert "{{Front}}" in qfmt
    assert "{{Audio}}" in qfmt
    assert "{{FrontDescription}}" in qfmt
    assert "<b>Descrição da frente:</b>" in qfmt
    assert "{{BackDescription}}" not in qfmt
    assert "{{Back}}" not in qfmt

    # Verso do card (afmt): Back + a descrição do VERSO + observações —
    # nunca a descrição da frente, que já foi mostrada.
    assert "{{Back}}" in afmt
    assert "{{BackDescription}}" in afmt
    assert "<b>Descrição do verso:</b>" in afmt
    assert "<b>Verso:</b>" in afmt
    assert "{{FrontDescription}}" not in afmt
