"""Regression coverage for scoped, read-only milestone history."""
from datetime import date, timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from order.forecast_presentation import panel_context
from order.forecast_service import recalculate
from order.milestone_history import choices, history_queryset
from order.models import Order, Packing, PackingItem
from order.scheduling_seed import seed_policy
from workflow.models import WorkFlow
from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class MilestoneHistoryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='milestone_history_admin', password=None)
        self.viewer = User.objects.create_user(username='milestone_history_viewer', password=None)
        self.policy, _ = seed_policy('order', user=self.admin, publish=True)
        self.packing_policy, _ = seed_policy('packing', user=self.admin, publish=True)
        self.order = self.make_order()
        self.client.force_login(self.admin)
        self.client.cookies['portal_scheduling_language'] = 'en'

    def make_order(self):
        order = Order.objects.create(quantity=100, production_lead_time=0, transportation_method='air')
        WorkFlow.objects.create(content_type=ContentType.objects.get_for_model(Order),
            object_id=order.pk, state='تایید مدیر فروش', current_state_name='تایید بازرگانی',
            wf_status=3, to_user=self.admin)
        return order

    def url(self, kind='order', obj=None):
        return reverse('scheduling:history', args=[kind, (obj or self.order).pk])

    def family(self, key, obj=None, kind='order'):
        return history_queryset(obj or self.order, choices(kind, False)[key]['target'])

    def test_revision_lookup_is_scoped_to_milestone_and_document(self):
        recalculate('order', self.order.pk)
        other = self.make_order()
        recalculate('order', other.pk)
        for key in ('gio_stage_entry', 'first_receipt', 'complete_receipt', 'first_gio_registration'):
            with self.subTest(key=key):
                expected = self.family(key).get(revision=1)
                response = self.client.get(self.url(), {'milestone':key, 'revision':1})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context['selected_panel']['current'].pk, expected.pk)
                self.assertEqual(len(response.context['rows']), 1)
                self.assertEqual(response.context['milestone'], key)
                self.assertContains(response, 'data-milestone-revision')
        self.assertEqual(self.client.get(self.url(), {'revision':1}).context['milestone'], 'complete_receipt')

    def test_changes_compare_previous_revision_of_same_target(self):
        recalculate('order', self.order.pk)
        before = self.family('gio_stage_entry').get(revision=1)
        Order.objects.filter(pk=self.order.pk).update(production_lead_time=10)
        recalculate('order', self.order.pk)
        after = self.family('gio_stage_entry').first()
        self.assertGreater(after.revision, before.revision)
        response = self.client.get(self.url(), {'milestone':'gio_stage_entry', 'revision':after.revision})
        self.assertEqual(response.status_code, 200)
        diagnostics = response.context['diagnostics']
        self.assertEqual(diagnostics['previous_revision'], before.revision)
        self.assertTrue(diagnostics['changes'])
        self.assertContains(response, 'data-revision-comparison')
        self.assertEqual(response.context['selected_panel']['current'].pk, after.pk)

    def test_empty_history_and_invalid_target(self):
        response = self.client.get(self.url(), {'milestone':'first_packing_registration'})
        self.assertContains(response, 'No stored revisions for this milestone yet.')
        self.assertEqual(self.client.get(self.url(), {'milestone':'not-a-target'}).status_code,404)
        self.assertEqual(self.client.get(self.url(), {'milestone':'first_receipt','revision':999}).status_code,404)
        self.assertEqual(self.client.get(self.url(), {'milestone':'first_receipt','revision':'invalid'}).status_code,404)
        self.assertEqual(self.client.get(self.url(), {'milestone':'first_receipt','revision':0}).status_code,404)
        missing_url = reverse('scheduling:history', args=['order', self.order.pk + 1000000])
        self.assertEqual(self.client.get(missing_url).status_code,404)

    def test_document_and_history_permissions(self):
        recalculate('order', self.order.pk)
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.url(), {'milestone':'gio_stage_entry'}).status_code,403)
        self.viewer.user_permissions.add(Permission.objects.get(content_type__app_label='workflow',
            codename='view_workflowforecast'))
        self.assertEqual(self.client.get(self.url(), {'milestone':'gio_stage_entry'}).status_code,403)
        context = panel_context(self.order,'order',self.viewer,False)
        # Reload the user so the permission cache is not used here.
        restricted = get_user_model().objects.create_user(username='no_history_permission',password=None)
        context = panel_context(self.order,'order',restricted,False)
        html = render_to_string('order/scheduling/panel.html',context)
        self.assertNotIn('?milestone=gio_stage_entry',html)
        self.assertNotIn('data-scheduling-queue',html)

    def test_live_queue_is_separate_and_get_does_not_write(self):
        recalculate('order', self.order.pk)
        job = WorkflowForecastRefresh.objects.create(workflow_key='order',object_id=self.order.pk,
            reason='manual',attempts=2,available_at=timezone.now()+timedelta(minutes=10),
            last_error='private debug detail',latest_policy=True)
        forecasts = list(WorkflowForecast.objects.values_list('pk','fingerprint','is_current').order_by('pk'))
        response = self.client.get(self.url(), {'milestone':'gio_stage_entry','revision':1})
        self.assertContains(response, 'Retry pending')
        self.assertNotContains(response, job.last_error)
        self.assertTrue(response.context['queue']['delayed'])
        self.assertEqual(response.context['queue']['attempts'],2)
        self.assertEqual(list(WorkflowForecast.objects.values_list('pk','fingerprint','is_current').order_by('pk')),forecasts)
        job.refresh_from_db()
        self.assertEqual(job.attempts,2)
        self.assertEqual(WorkflowForecastRefresh.objects.count(),1)

    def test_event_units_and_historical_panel_do_not_show_live_overview(self):
        recalculate('order', self.order.pk)
        response = self.client.get(self.url(), {'milestone':'trade_start','revision':1})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['diagnostics']['unit'],'event')
        self.assertContains(response,'quantity 1 does not mean one product unit')
        self.assertNotContains(response,'data-order-schedule-overview')
        self.assertFalse(response.context['selected_panel']['actual_stages'])

    def test_packing_target_allowlist(self):
        packing = Packing.objects.create(shipment_type='air')
        PackingItem.objects.create(packing=packing,order=self.order,quantity=100)
        recalculate('packing',packing.pk)
        response = self.client.get(self.url('packing',packing),{'milestone':'shipping_entry','revision':1})
        self.assertEqual(response.status_code,200)
        self.assertEqual(len(response.context['milestone_options']),3)
        self.assertEqual(response.context['selected_panel']['current'].target_stage,'packing.shipping')
        self.assertEqual(self.client.get(self.url('packing',packing),{'milestone':'gio_stage_entry'}).status_code,404)

    def test_overview_links_all_milestones_for_authorized_user(self):
        context = panel_context(self.order,'order',self.admin,False)
        output = render_to_string('order/scheduling/panel.html',context)
        for key in choices('order',False):
            self.assertIn('?milestone='+key,output)
        self.assertIn('data-scheduling-queue',output)
