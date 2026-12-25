import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError

from workflow.models import CalendarVersion
from workflow.scheduling.calendar_days import MAX_BYTES, preview_holiday_import, apply_holiday_import


class Command(BaseCommand):
    help = 'Preview or import a local CSV/JSON calendar dataset to an explicit draft version.'

    def add_arguments(self, parser):
        parser.add_argument('--user', required=True)
        parser.add_argument('--version-id', type=int, required=True)
        parser.add_argument('--file', required=True)
        parser.add_argument('--format', choices=('csv', 'json'))
        parser.add_argument('--source', required=True)
        parser.add_argument('--reference', required=True)
        parser.add_argument('--start-date', required=True)
        parser.add_argument('--end-date', required=True)
        parser.add_argument('--completeness', required=True, choices=('complete', 'partial'))
        parser.add_argument('--replace', action='store_true')
        parser.add_argument('--reason', default='')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--preview-token')

    def handle(self, *args, **options):
        User = get_user_model()
        try:
            user = User.objects.get(**{User.USERNAME_FIELD: options['user']})
            path = Path(options['file'])
            file_format = options['format'] or path.suffix.lower().lstrip('.')
            with path.open('rb') as stream:
                payload = stream.read(MAX_BYTES + 1)
            kwargs = dict(user=user, payload=payload, file_format=file_format,
                          source=options['source'], reference=options['reference'],
                          start_date=options['start_date'], end_date=options['end_date'],
                          completeness=options['completeness'], replace=options['replace'],
                          reason=options['reason'])
            if options['apply']:
                if not options['preview_token']:
                    raise CommandError('--apply requires --preview-token from a matching preview.')
                result = apply_holiday_import(options['version_id'], preview_token=options['preview_token'], **kwargs)
            else:
                result = preview_holiday_import(options['version_id'], **kwargs)
        except (User.DoesNotExist, CalendarVersion.DoesNotExist, PermissionDenied,
                ValidationError, IntegrityError, OSError) as exc:
            raise CommandError(str(exc) or 'Holiday import denied or conflicted.') from exc
        self.stdout.write(json.dumps({'applied': options['apply'], **result}, ensure_ascii=False, indent=2))
