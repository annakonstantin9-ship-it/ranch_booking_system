from datetime import datetime, timedelta
from models import db, Horse, Guide, RideSlot


RIDE_DURATION = 60  # minutes


def calculate_daily_capacity(date):
    """
    Calculates total ride capacity for a specific day.
    """

    horses = Horse.query.filter_by(is_available=True).all()
    guides = Guide.query.filter_by(is_available=True).all()

    total_horse_capacity = sum(h.max_rides_per_day for h in horses)

    total_guide_capacity = sum(
        (g.max_hours_per_day * 60) // RIDE_DURATION for g in guides
    )

    return min(total_horse_capacity, total_guide_capacity)


def generate_schedule(date, start_hour=9, end_hour=17):
    """
    Generates standardized ride slots for the day.
    """

    RideSlot.query.filter_by(date=date).delete()

    capacity = calculate_daily_capacity(date)

    start = datetime.combine(date, datetime.min.time()).replace(hour=start_hour)
    end = datetime.combine(date, datetime.min.time()).replace(hour=end_hour)

    total_slots = int((end - start).total_seconds() / 60 / RIDE_DURATION)

    for i in range(total_slots):
        slot_time = start + timedelta(minutes=i * RIDE_DURATION)

        slot = RideSlot(
            date=date,
            start_time=slot_time.time(),
            duration_minutes=RIDE_DURATION,
            max_riders=capacity
        )

        db.session.add(slot)

    db.session.commit()

def recalculate_day(date):
    """
    Recalculate all ride capacities if horse/guide changes.
    """

    capacity = calculate_daily_capacity(date)

    slots = RideSlot.query.filter_by(date=date).all()

    for slot in slots:
        slot.max_riders = capacity

        if slot.current_riders > capacity:
            slot.current_riders = capacity

    db.session.commit()