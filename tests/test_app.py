from dataclasses import replace

import pandas as pd

import app
import production_utils


def build_isolated_app(tmp_path, monkeypatch):
    settings = replace(
        app.SETTINGS,
        database_url=f"sqlite:///{tmp_path / 'inspection_test.db'}",
        require_login=False,
        seed_demo_data=True,
        base_dir=tmp_path,
    )
    engine = production_utils.create_app_engine(settings.database_url)
    monkeypatch.setattr(app, "SETTINGS", settings)
    monkeypatch.setattr(app, "ENGINE", engine)
    return engine


def test_validate_component_id_rules():
    assert app.validate_component_id("COMP-1251")
    assert app.validate_component_id("COMP-AXLE-200")
    assert not app.validate_component_id("1251")
    assert not app.validate_component_id("COMP 1251")


def test_setup_database_and_add_inspection(tmp_path, monkeypatch):
    engine = build_isolated_app(tmp_path, monkeypatch)
    app.setup_database()
    seeded = app.load_data()
    assert not seeded.empty

    app.add_inspection(
        {
            "component_id": "COMP-9999",
            "production_line": "Line A",
            "inspector": "M. Bauer",
            "inspection_date": pd.Timestamp("2026-04-11").date(),
            "result": "Pass",
            "defect_type": "No defect",
            "comments": "Released",
            "shift": "Early",
            "created_by": "tester",
            "created_at": pd.Timestamp("2026-04-11T08:00:00Z").to_pydatetime(),
        }
    )

    loaded = app.load_data()
    assert "COMP-9999" in loaded["component_id"].tolist()
    app.METADATA.drop_all(engine)
