import os

from django.core.management.base import BaseCommand, CommandError

from accounts.services import create_user_record
from core.audit import log_audit
from core.constants import Roles
from core.indexes import ensure_indexes
from core.mongo import Collections, col


class Command(BaseCommand):
    help = 'Create an initial production-safe Administrator account in MongoDB.'

    def add_arguments(self, parser):
        parser.add_argument('--email', default=os.environ.get('INITIAL_ADMIN_EMAIL'))
        parser.add_argument('--phone', default=os.environ.get('INITIAL_ADMIN_PHONE'))
        parser.add_argument('--full-name', default=os.environ.get('INITIAL_ADMIN_NAME', 'System Administrator'))
        parser.add_argument('--password', default=os.environ.get('INITIAL_ADMIN_PASSWORD'))

    def handle(self, *args, **options):
        ensure_indexes()
        email = (options.get('email') or '').strip().lower()
        phone = (options.get('phone') or '').strip()
        full_name = (options.get('full_name') or 'System Administrator').strip()
        password = options.get('password') or ''

        if not email or not phone or not password:
            raise CommandError(
                'Provide --email, --phone, and --password (or INITIAL_ADMIN_EMAIL/PHONE/PASSWORD env vars).'
            )
        if len(password) < 8:
            raise CommandError('Admin password must be at least 8 characters long.')

        if col(Collections.USERS).find_one({'email': email}, {'_id': 1}):
            self.stdout.write(self.style.WARNING(f'Admin with email {email} already exists. Skipping.'))
            return

        user = create_user_record(
            email=email,
            phone=phone,
            full_name=full_name,
            password=password,
            role=Roles.ADMIN,
            is_staff=True,
            is_superuser=True,
        )
        log_audit(
            actor=user,
            action='initial_admin_created',
            resource_type='user',
            resource_id=user.id,
            details={'email': user.email, 'role': Roles.ADMIN},
        )
        self.stdout.write(self.style.SUCCESS(f'Created initial admin: {user.email}'))
