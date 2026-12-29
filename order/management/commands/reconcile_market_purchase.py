"""Offline recovery only. No Sepidar calls or retries."""
import json
from getpass import getpass
from pathlib import Path
from uuid import UUID

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError

from order.market_purchase import Attempt, BLOCKING, PurchaseError, reconcile


class Command(BaseCommand):
    help = 'Inspect unresolved market purchases or record verified external evidence.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=['list', 'review', 'resolve'])
        parser.add_argument('--reviewer', required=True)
        parser.add_argument('--attempt', type=UUID)
        parser.add_argument('--evidence', type=Path)
        parser.add_argument('--reason')
        parser.add_argument('--confirm-quiescent', action='store_true')
        parser.add_argument('--approve', type=UUID)

    def handle(self, *args, **opts):
        reviewer = get_user_model().objects.filter(
            username=opts['reviewer'], is_active=True, is_superuser=True).first()
        if not reviewer or not check_password(getpass('Reviewer password: '), reviewer.password):
            raise CommandError('Active superuser authentication required.')
        key = opts['attempt']
        if opts['action'] == 'list':
            for attempt in Attempt.objects.filter(state__in=BLOCKING).order_by('created_at'):
                self.stdout.write(f'{attempt.pk} {attempt.state} {attempt.created_at} actor={attempt.actor_id}')
            return
        attempt = Attempt.objects.filter(pk=key).first()
        if not attempt or not opts['evidence']:
            raise CommandError('Specify an existing attempt and a sanitized evidence file.')
        try:
            evidence = json.loads(opts['evidence'].read_text())
            if not isinstance(evidence, dict) or evidence.get('submission_id') != str(key):
                raise CommandError('Evidence must identify this submission.')
            if opts['action'] == 'review':
                self.stdout.write(json.dumps(dict(
                    attempt=str(key), state=attempt.state, actor=attempt.actor_id, supplier=attempt.supplier_ref,
                    outcome=attempt.outcome, lines=list(attempt.lines.values('order_id', 'item_ref',
                                                                           'quantity', 'snapshot')),
                    evidence=evidence), indent=2))
                return
            if opts['approve'] != key or not opts['confirm_quiescent'] or not opts['reason']:
                raise CommandError('Require matching --approve UUID, --confirm-quiescent and --reason.')
            resolved = reconcile(key, reviewer, evidence, opts['reason'])
            self.stdout.write(f'{key} {resolved.state}')
        except (OSError, ValueError, TypeError, KeyError, IntegrityError, PurchaseError) as exc:
            raise CommandError('Evidence or local state conflict. Verify before proceeding.') from exc
