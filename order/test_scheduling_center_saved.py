"""Phase 13C-2: preference persistence, authorization and report parity."""
from io import BytesIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import Permission
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from openpyxl import load_workbook

from workflow.scheduling.models import WorkflowForecast, WorkflowForecastRefresh
from .models import SchedulingSavedView
from . import test_scheduling_center_sales as sales_tests


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class SchedulingCentreSavedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        sales_tests.SchedulingCentreSalesTests.setUpTestData.__func__(cls)

    def setUp(self):
        self.url = reverse('order:scheduling.center')
        self.actions = reverse('order:scheduling.saved_views')
        self.client.force_login(self.viewer)

    def query(self,kind='order',extra=''):
        if kind=='invoice':
            return 'kind=invoice&factor_id=%s&facet=all%s' % (self.invoice.pk,extra)
        return ('kind=order&factor_id=%s&milestone=complete_receipt&sort=document'
                '&facet=all&columns_selected=1&columns=document%s') % (self.invoice.pk,extra)

    def action(self,action='create',name='My view',kind='order',query=None,**extra):
        return self.client.post(self.actions,dict(action=action,name=name,kind=kind,lang='en',
            query=self.query(kind) if query is None else query,**extra),HTTP_ACCEPT='application/json')

    def create_view(self,**kwargs):
        self.assertEqual(self.action(**kwargs).status_code,200)
        return SchedulingSavedView.objects.get(owner=self.viewer,name=kwargs.get('name','My view'))

    def test_create_apply_fragment_and_excel_same_scope(self):
        before = (WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count())
        view = self.create_view(query=self.query(extra='&page=9&export=xlsx&_fragment=1&lookup=sku&term=test&lang=fa'),
                                owner=self.admin.pk)
        self.assertEqual(view.owner_id,self.viewer.pk)
        self.assertEqual(view.filters,{'factor_id':[str(self.invoice.pk)],'milestone':['complete_receipt'],
            'sort':['document'],'facet':['all'],'columns_selected':['1'],'columns':['document']})
        with patch('order.forecast_service.recalculate',side_effect=AssertionError('GET recalculates')):
            page = self.client.get(self.url,{'saved_view':view.pk,'lang':'en','_fragment':'1'})
        self.assertEqual(page.status_code,200)
        self.assertEqual(page['X-Scheduling-Fragment'],'1')
        self.assertNotContains(page,self.hidden_customer.title)
        self.assertEqual([o.pk for o in page.context['page'].object_list],[self.shared.pk])
        canonical = page['X-Scheduling-Query']
        self.assertNotIn('saved_view',parse_qs(canonical))
        self.assertNotIn('_fragment',parse_qs(canonical))
        self.assertEqual(parse_qs(canonical)['columns'],['document'])
        self.assertEqual(parse_qs(canonical)['lang'],['en'])
        normal = self.client.get(self.url,{'saved_view':view.pk,'lang':'en'})
        self.assertEqual(normal.status_code,302)
        self.assertEqual(urlsplit(normal['Location']).query,canonical)
        self.assertContains(self.client.get(normal['Location']),'data-sc-saved-panel')
        export = self.client.get(self.url+'?'+canonical+'&export=xlsx')
        self.assertEqual(list(load_workbook(BytesIO(export.content)).active.values),
                         [('Document',),(self.shared.order_number,)])
        self.assertEqual(before,(WorkflowForecast.objects.count(),WorkflowForecastRefresh.objects.count()))

    def test_update_rename_delete_and_no_js_post(self):
        view = self.create_view()
        self.assertEqual(self.action('rename',name='Renamed',view_id=view.pk).status_code,200)
        view.refresh_from_db()
        self.assertEqual(view.name,'Renamed')
        self.assertEqual(view.kind,'order')
        self.assertEqual(self.action('replace',kind='invoice',view_id=view.pk).status_code,200)
        view.refresh_from_db()
        self.assertEqual(view.kind,'invoice')
        self.assertEqual(view.filters,{'factor_id':[str(self.invoice.pk)],'facet':['all']})
        result = self.client.get(self.url,{'saved_view':view.pk,'_fragment':'1','lang':'fa'})
        self.assertContains(result,'data-invoice-supply-table')
        self.assertEqual(parse_qs(result['X-Scheduling-Query'])['kind'],['invoice'])
        self.assertEqual(parse_qs(result['X-Scheduling-Query'])['lang'],['fa'])
        redirect = self.client.post(self.actions,{'action':'delete','view_id':view.pk,
            'kind':'invoice','query':self.query('invoice'),'lang':'en'})
        self.assertEqual(redirect.status_code,302)
        self.assertEqual(parse_qs(urlsplit(redirect['Location']).query)['kind'],['invoice'])
        self.assertFalse(SchedulingSavedView.objects.filter(pk=view.pk).exists())

    def test_private_even_for_superuser_and_no_get_mutation(self):
        view = self.create_view(name='Only my view')
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(self.url),'Only my view')
        self.assertEqual(self.client.get(self.url,{'saved_view':view.pk}).status_code,404)
        original_filters = view.filters
        original_updated = view.updated_at
        missing_id = SchedulingSavedView.objects.order_by('-pk').first().pk + 1
        for action in ('replace','rename','delete'):
            with self.subTest(action=action):
                denied = self.action(action,view_id=view.pk)
                missing = self.action(action,view_id=missing_id)
                self.assertEqual(denied.status_code,404)
                self.assertEqual(missing.status_code,404)
                self.assertEqual(denied.json(),missing.json())
                self.assertEqual(denied.json(),{'error':'نما یافت نشد / Saved view not found'})
                self.assertIn('no-store',denied['Cache-Control'])
                for ident in (view.pk,missing_id):
                    fallback = self.client.post(self.actions,{
                        'action':action,'name':'Attempted change','kind':'order',
                        'view_id':ident,'query':self.query(),'lang':'en'})
                    self.assertEqual(fallback.status_code,404)
                    self.assertEqual(fallback.content,denied.json()['error'].encode('utf-8'))
        method_error = self.client.get(self.actions)
        self.assertEqual(method_error.status_code,405)
        self.assertEqual(method_error['Allow'],'POST')
        view.refresh_from_db()
        self.assertEqual(view.name,'Only my view')
        self.assertEqual(view.owner_id,self.viewer.pk)
        self.assertEqual(view.kind,'order')
        self.assertEqual(view.schema_version,1)
        self.assertEqual(view.filters,original_filters)
        self.assertEqual(view.updated_at,original_updated)
        self.assertEqual(self.action(name='Only my view').status_code,200)
        self.assertEqual(SchedulingSavedView.objects.count(),2)

    def test_kind_permission_revoked_and_object_scope_rechecked(self):
        view = self.create_view(kind='invoice')
        permission = Permission.objects.get(content_type__app_label='factor',codename='view_factor')
        self.viewer.user_permissions.remove(permission)
        self.assertNotContains(self.client.get(self.url),view.name)
        self.assertEqual(self.client.get(self.url,{'saved_view':view.pk}).status_code,403)
        self.assertEqual(self.action('replace',view_id=view.pk).status_code,403)
        self.assertEqual(self.action(kind='packing',query='kind=packing&milestone=complete_receipt&columns_selected=1').status_code,403)
        # Revoking invoice access must also narrow an already saved order
        # relationship rather than disclose the old result.
        self.viewer.user_permissions.add(permission)
        other = self.create_view(name='Order relationship')
        self.viewer.user_permissions.remove(permission)
        response = self.client.get(self.url,{'saved_view':other.pk,'_fragment':'1','lang':'en'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.context['page'].paginator.count,0)

    def test_invalid_fields_cross_kind_versions_and_names(self):
        for extra in ('&secret=x','&sort=unknown','&columns=bad','&factor_id=123',
                      '&date_from=2026-12-05&date_to=2026-12-01'):
            self.assertEqual(self.action(query=self.query(extra=extra)).status_code,400,extra)
        self.assertEqual(self.action(query=self.query('invoice')+'&columns=document',kind='invoice').status_code,400)
        self.assertEqual(self.action(query=self.query('invoice')).status_code,400)
        self.assertEqual(self.action(query=self.query().replace('&columns_selected=1','')).status_code,400)
        self.assertEqual(self.action(name=' ').status_code,400)
        self.assertEqual(self.action(name='x'*81).status_code,400)
        self.assertEqual(self.action(query='x'*4097).status_code,400)
        self.assertFalse(SchedulingSavedView.objects.exists())
        view = self.create_view()
        self.assertEqual(self.action().status_code,409)
        view.schema_version=99
        view.save(update_fields=['schema_version'])
        self.assertEqual(self.client.get(self.url,{'saved_view':view.pk}).status_code,400)
        self.assertContains(self.client.get(self.url,{'lang':'en'}),'Needs updating')
        self.assertEqual(self.action('replace',view_id=view.pk).status_code,200)
        view.refresh_from_db()
        self.assertEqual(view.schema_version,1)
        view.filters['removed_field']=['x']
        view.save(update_fields=['filters'])
        self.assertEqual(self.client.get(self.url,{'saved_view':view.pk,'_fragment':'1'}).status_code,400)
        self.assertEqual(self.action('delete',view_id=view.pk).status_code,200)

    def test_quota_csrf_no_store_and_anonymous(self):
        secure = Client(enforce_csrf_checks=True)
        secure.force_login(self.viewer)
        data = {'action':'create','kind':'order','name':'CSRF view','query':self.query(),'lang':'en'}
        self.assertEqual(secure.post(self.actions,data).status_code,403)
        page = secure.get(self.url)
        self.assertIn('no-store',page['Cache-Control'])
        token = secure.cookies['csrftoken'].value
        posted = secure.post(self.actions,data,HTTP_X_CSRFTOKEN=token,HTTP_ACCEPT='application/json')
        self.assertEqual(posted.status_code,200)
        self.assertIn('no-store',posted['Cache-Control'])
        with patch('order.scheduling_center_saved.MAX_VIEWS',1):
            self.assertEqual(self.action(name='Second').status_code,400)
        self.client.logout()
        self.assertEqual(self.action().status_code,302)
        self.assertEqual(SchedulingSavedView.objects.count(),1)

    def test_packing_schema_and_explicit_empty_columns(self):
        self.client.force_login(self.admin)
        data = 'kind=packing&milestone=complete_receipt&columns_selected=1&sort=date&facet=all'
        self.assertEqual(self.action(kind='packing',query=data+'&columns=sku').status_code,400)
        self.assertEqual(self.action(kind='packing',query=data).status_code,200)
        view = SchedulingSavedView.objects.get(owner=self.admin)
        self.assertEqual(view.filters['columns'],['document'])
        page = self.client.get(self.url,{'saved_view':view.pk,'_fragment':'1','lang':'en'})
        self.assertEqual(page.status_code,200)
        self.assertEqual(page.context['kind'],'packing')
        self.assertEqual(page.context['headers'],['Document'])
