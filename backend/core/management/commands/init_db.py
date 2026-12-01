from django.core.management.base import BaseCommand, CommandError

from core.indexes import ensure_indexes
from core.mongo import get_db


class Command(BaseCommand):
    help = 'Initialize MongoDB database collections and indexes for farmer_procurement_db.'

    def handle(self, *args, **options):
        try:
            db = get_db()
            db.command('ping')
        except Exception as exc:
            raise CommandError(f'Failed to connect to MongoDB: {exc}')

        summary = ensure_indexes()
        self.stdout.write(self.style.SUCCESS(f"Connected to MongoDB database '{db.name}'."))
        for name, count in summary.items():
            self.stdout.write(f'  - {name:<22}: {count} index(es) ensured')
        self.stdout.write(self.style.SUCCESS('MongoDB initialization complete.'))
