import json

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError

from workflow.scheduling.calendar_provisioning import provision_calendars


class Command(BaseCommand):
    help = 'Preview or explicitly create the four initial calendar drafts. Never publishes.'

    def add_arguments(self, parser):
        parser.add_argument('--user', required=True, help='Authorized user username')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--include-hong-kong', action='store_true',
                            help='Also provision the separate Hong Kong general holiday calendar.')

    def handle(self, *args, **options):
        User = get_user_model()
        try:
            user = User.objects.get(**{User.USERNAME_FIELD: options['user']})
            result = provision_calendars(user=user, apply=options['apply'],
                                         include_hong_kong=options['include_hong_kong'])
        except (User.DoesNotExist, PermissionDenied, ValidationError, IntegrityError) as exc:
            raise CommandError(str(exc) or 'Calendar provisioning denied or conflicted.') from exc
        self.stdout.write(json.dumps({'applied': options['apply'], 'calendars': result},
                                     ensure_ascii=False, indent=2))
