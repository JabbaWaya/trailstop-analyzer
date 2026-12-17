from trailstop.identifiers import parse_identifier_list


def test_parses_mixed_list_with_header_and_duplicates():
    parsed = parse_identifier_list("Kennung;Name\nA0Q4DC;SAP\nie00b4l5yc18;ETF\nA0Q4DC;nochmal")
    assert parsed.valid == ["A0Q4DC", "IE00B4L5YC18"]
    assert parsed.duplicates == ["A0Q4DC"]
    assert parsed.invalid == []


def test_reports_invalid_identifiers_with_reason():
    parsed = parse_identifier_list("IE00B4L5YC19\nBAD\n\n965515")
    assert parsed.valid == ["965515"]
    assert parsed.invalid == [
        ("IE00B4L5YC19", "ISIN-Prüfziffer ungültig"),
        ("BAD", "weder ISIN noch WKN"),
    ]


def test_empty_input_has_no_results():
    parsed = parse_identifier_list("  \n ; , ")
    assert parsed.valid == []
    assert parsed.invalid == []
    assert parsed.duplicates == []
