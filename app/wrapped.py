from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import case, extract, func, select, union

from .models import AccessoriesHistory, Animal, FoodHistory, Guest, db


YEAR = 2026
MONTH_NAMES = ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez")
FULL_MONTH_NAMES = (
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
)


def _during(column, start, end):
    """Use a half-open date range for indexed dates in SQLite and MariaDB."""
    return (column >= start, column < end)


def _count(model, *conditions):
    """Count in SQL without loading personal records into the public view."""
    return db.session.scalar(select(func.count()).select_from(model).where(*conditions)) or 0


def build_wrapped_stats(today=None):
    """Aggregate only this deployment's 2026 activity, excluding future records."""
    today = today or datetime.now(ZoneInfo("Europe/Berlin")).date()
    start = date(YEAR, 1, 1)
    last_day = date(YEAR, 12, 31)
    through = min(today, last_day)
    end = max(start, through + timedelta(days=1))
    food_range = _during(FoodHistory.distributed_on, start, end)
    accessory_range = _during(AccessoriesHistory.distributed_on, start, end)

    reached_guests = union(
        select(FoodHistory.guest_id).where(*food_range),
        select(AccessoriesHistory.guest_id).where(*accessory_range),
    ).subquery()
    activity_dates = union(
        select(FoodHistory.distributed_on).where(*food_range),
        select(AccessoriesHistory.distributed_on).where(*accessory_range),
    ).subquery()

    species_group = case(
        (Animal.species == "Hund", "Hunde"),
        (Animal.species == "Katze", "Katzen"),
        else_="Weitere Tiere",
    )
    species_counts = dict(db.session.execute(
        select(species_group, func.count())
        .join(reached_guests, reached_guests.c.guest_id == Animal.guest_id)
        .where(Animal.created_on < end)
        .group_by(species_group)
    ).all())
    animal_count = sum(species_counts.values())
    species = [
        {
            "name": name,
            "count": species_counts.get(name, 0),
            "percent": round(species_counts.get(name, 0) * 100 / animal_count) if animal_count else 0,
            "icon": icon,
        }
        for name, icon in (("Hunde", "dog"), ("Katzen", "cat"), ("Weitere Tiere", "paw"))
    ]

    month_number = extract("month", FoodHistory.distributed_on)
    monthly_counts = dict(db.session.execute(
        select(month_number, func.count()).where(*food_range).group_by(month_number)
    ).all())
    months = [
        {
            "name": name,
            "full_name": FULL_MONTH_NAMES[index - 1],
            "count": monthly_counts.get(index, 0),
            "future": date(YEAR, index, 1) > today,
        }
        for index, name in enumerate(MONTH_NAMES, 1)
    ]
    peak_count = max(month["count"] for month in months)
    for month in months:
        month["height"] = round(month["count"] * 100 / peak_count) if peak_count else 0
    peak_months = [month["full_name"] for month in months if month["count"] == peak_count] if peak_count else []

    return {
        "year": YEAR,
        "as_of": through.strftime("%d.%m.%Y") if today >= start else None,
        "partial": today < last_day,
        "food_count": _count(FoodHistory, *food_range),
        "accessory_count": _count(AccessoriesHistory, *accessory_range),
        "household_count": db.session.scalar(select(func.count()).select_from(reached_guests)) or 0,
        "animal_count": animal_count,
        "new_household_count": _count(Guest, *_during(Guest.created_on, start, end)),
        "activity_days": db.session.scalar(select(func.count()).select_from(activity_dates)) or 0,
        "species": species,
        "months": months,
        "peak_months": peak_months,
        "peak_count": peak_count,
    }
