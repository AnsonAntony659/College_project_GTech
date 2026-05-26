from datetime import time, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from pro1.models import DeliveryTimeSlot


class Command(BaseCommand):
    help = 'Seed delivery time slots for the next 7 days'

    def handle(self, *args, **options):
        today = timezone.localdate()
        slots = [
            (time(9, 0), time(12, 0)),
            (time(12, 0), time(15, 0)),
            (time(15, 0), time(18, 0)),
            (time(18, 0), time(21, 0)),
        ]
        created_count = 0
        for day_offset in range(7):
            slot_date = today + timedelta(days=day_offset)
            for start, end in slots:
                _, created = DeliveryTimeSlot.objects.get_or_create(
                    date=slot_date,
                    start_time=start,
                    end_time=end,
                    defaults={'max_orders': 25, 'is_active': True},
                )
                if created:
                    created_count += 1
        self.stdout.write(self.style.SUCCESS(f'Created {created_count} delivery slots.'))
