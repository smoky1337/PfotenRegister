from datetime import date

import pytest

from app.models import AccessoriesHistory, Animal, FoodHistory, Guest, db
from app.wrapped import build_wrapped_stats


@pytest.fixture
def wrapped_data(app):
    """Include duplicate visits, year boundaries and private sentinel values."""
    with app.app_context():
        for code, created in (
            ("private-code-a", date(2025, 1, 1)),
            ("private-code-b", date(2026, 1, 1)),
            ("private-code-c", date(2026, 3, 1)),
        ):
            db.session.add(Guest(
                id=code, number=f"private-number-{code}", firstname="PrivateFirstname",
                lastname="PrivateLastname", email="secret-contact@example.org",
                address="SecretAddress", notes="SecretGuestNotes",
                member_since=created, created_on=created, updated_on=created,
            ))
        db.session.flush()
        for day in (date(2026, 1, 1), date(2026, 1, 1), date(2026, 6, 15), date(2026, 6, 16)):
            db.session.add(FoodHistory(
                guest_id="private-code-a", distributed_on=day, comment="SecretFoodComment",
            ))
        for day in (date(2025, 12, 31), date(2027, 1, 1)):
            db.session.add(FoodHistory(guest_id="private-code-c", distributed_on=day))
        for day in (date(2026, 1, 1), date(2026, 3, 1)):
            db.session.add(AccessoriesHistory(
                guest_id="private-code-b", distributed_on=day,
                item="SecretAccessoryItem", comment="SecretAccessoryComment",
            ))
        for code, species, created in (
            ("private-code-a", "Hund", date(2025, 1, 1)),
            ("private-code-a", "Katze", date(2026, 1, 1)),
            ("private-code-b", "Vogel", date(2026, 1, 1)),
            ("private-code-c", "Hund", date(2026, 1, 1)),
            ("private-code-a", "Katze", date(2026, 6, 16)),
        ):
            db.session.add(Animal(
                guest_id=code, species=species, name="SecretAnimalName", identification="SecretChip",
                illnesses="SecretIllness", created_on=created, updated_on=created, status=True,
            ))
        db.session.commit()


def test_aggregates_distinct_households_and_dates_with_exact_cutoff(app, wrapped_data):
    with app.app_context():
        stats = build_wrapped_stats(today=date(2026, 6, 15))
    assert stats["food_count"] == 3
    assert stats["accessory_count"] == 2
    assert stats["household_count"] == 2
    assert stats["activity_days"] == 3
    assert stats["new_household_count"] == 2
    assert stats["animal_count"] == 3
    assert [(item["name"], item["count"]) for item in stats["species"]] == [
        ("Hunde", 1), ("Katzen", 1), ("Weitere Tiere", 1),
    ]
    assert [month["count"] for month in stats["months"]] == [2, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0]
    assert stats["peak_months"] == ["Januar"]
    assert stats["months"][6]["future"] is True
    assert stats["as_of"] == "15.06.2026"
    assert stats["partial"] is True


def test_final_year_stays_fixed_in_following_year(app, wrapped_data):
    with app.app_context():
        stats = build_wrapped_stats(today=date(2027, 8, 1))
    assert stats["food_count"] == 4
    assert stats["household_count"] == 2
    assert stats["animal_count"] == 4
    assert stats["as_of"] == "31.12.2026"
    assert stats["partial"] is False
    assert stats["peak_months"] == ["Januar", "Juni"]
    assert all(not month["future"] for month in stats["months"])


@pytest.mark.parametrize("today", [date(2025, 12, 31), date(2026, 6, 15)])
def test_empty_database_has_no_fabricated_totals(app, today):
    with app.app_context():
        stats = build_wrapped_stats(today=today)
    for key in ("food_count", "accessory_count", "household_count", "animal_count", "activity_days", "new_household_count"):
        assert stats[key] == 0
    assert stats["peak_months"] == []
    assert len(stats["months"]) == 12


def test_before_year_does_not_publish_future_records(app, wrapped_data):
    with app.app_context():
        stats = build_wrapped_stats(today=date(2025, 12, 31))
    assert stats["food_count"] == stats["household_count"] == stats["animal_count"] == 0
    assert stats["new_household_count"] == 0
    assert stats["as_of"] is None


def test_public_page_is_standalone_and_contains_no_personal_records(client, app, monkeypatch, wrapped_data):
    monkeypatch.setattr(
        "app.routes.wrapped_routes.build_wrapped_stats",
        lambda: build_wrapped_stats(today=date(2026, 6, 15)),
    )
    monkeypatch.setitem(app.config, "SETTINGS", {
        "name": {"value": "Tiertafel Musterstadt"},
        "adminEmail": {"value": "private-admin@example.org"},
        "logourl": {"value": "https://private-image.example.org/tracker"},
    })

    def private_context_must_not_run():
        raise AssertionError("Private template context processor invoked")

    monkeypatch.setitem(app.template_context_processors, None, [private_context_must_not_run])
    response = client.get("/wrapped2026?guest_id=private-code-a")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    page = response.get_data(as_text=True)
    assert '<html lang="de">' in page
    assert "Tiertafel Musterstadt" in page
    assert 'data-count="3"' in page
    for private_value in (
        "private-code-", "private-number-", "PrivateFirstname", "PrivateLastname",
        "secret-contact@", "SecretAddress", "SecretGuestNotes", "SecretFoodComment",
        "SecretAccessoryItem", "SecretAccessoryComment", "SecretAnimalName", "SecretChip",
        "SecretIllness", "private-admin@", "private-image.example.org",
    ):
        assert private_value not in page
    assert client.get("/guest/list").status_code == 302


def test_empty_public_page_and_head_work_without_login(client):
    response = client.get("/wrapped2026")
    assert response.status_code == 200
    assert "Startlöchern" in response.get_data(as_text=True)
    assert client.head("/wrapped2026").status_code == 200


def test_public_failure_hides_database_details(client, app, monkeypatch):
    def fail_query():
        raise RuntimeError("SecretDatabasePassword and private-host.internal")

    monkeypatch.setattr("app.routes.wrapped_routes.build_wrapped_stats", fail_query)
    response = client.get("/wrapped2026")
    assert response.status_code == 503
    page = response.get_data(as_text=True)
    assert "gerade nicht verfügbar" in page
    assert "SecretDatabasePassword" not in page
    assert "private-host.internal" not in page
    assert "Traceback" not in page


def test_public_organization_name_is_escaped(client, app, monkeypatch):
    monkeypatch.setitem(app.config, "SETTINGS", {"name": {"value": '<script>alert("name")</script>'}})
    response = client.get("/wrapped2026")
    assert response.status_code == 200
    assert '<script>alert("name")</script>' not in response.get_data(as_text=True)


def test_only_current_instance_data_contributes(app, wrapped_data):
    from app import create_app

    other_app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with other_app.app_context():
        try:
            assert build_wrapped_stats(today=date(2026, 6, 15))["food_count"] == 0
        finally:
            db.session.remove()
            db.drop_all()
    with app.app_context():
        assert build_wrapped_stats(today=date(2026, 6, 15))["food_count"] == 3
