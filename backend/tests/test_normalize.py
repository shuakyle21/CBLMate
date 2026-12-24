from app.parsers.text import normalize


def test_normalize():
    assert normalize("  The Role and objective of the   team ") == "role and objective of team"
    assert normalize("Role and objective\nof team") == "role and objective of team"
    assert normalize("") == ""
    assert normalize("role of team") != normalize("role and objective of team")
