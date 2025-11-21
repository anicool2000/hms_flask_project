def test_blueprints_registered(app):
    names = [bp.name for bp in app.blueprints.values()]
    assert "auth" in names
    assert "admin" in names
    assert "doctor" in names
    assert "patient" in names
