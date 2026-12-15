"""Regression coverage for the Train item-cost management screens."""
import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase

from core.views import CustomAjaxDataTable
from extra_data.models import Item
from extra_data.views import ItemListUpdate
from inquiry.forms import SkuCreateForm
from inquiry.views import SkuListDataTableView


class TrainItemCostTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def user(self, groups=(), superuser=False, authenticated=True):
        memberships = Mock()
        memberships.filter.side_effect = lambda **kwargs: SimpleNamespace(
            exists=lambda: (kwargs.get('name') in groups if 'name' in kwargs
                            else bool(set(kwargs.get('name__in', ())) & set(groups)))
        )
        memberships.values_list.return_value = list(groups)
        return SimpleNamespace(is_authenticated=authenticated, is_superuser=superuser, groups=memberships)

    def item(self, train=4.5):
        return SimpleNamespace(
            train_extra_cost_percentage=train, extra_cost_percentage=1,
            sea_extra_cost_percentage=2, air_extra_cost_percentage=3,
            express_extra_cost_percentage=4, extra_data=SimpleNamespace(),
            save=Mock(),
        )

    def post(self, payload, items, user=None):
        request = self.factory.post('/extra_data/item/list/update/', json.dumps(payload),
                                    content_type='application/json')
        request.user = user or self.user(groups=('CEO',))
        with patch('extra_data.views.Item.objects.filter', return_value=items) as query:
            response = ItemListUpdate.as_view()(request)
        return response, query, request

    def test_bulk_update_selected_items_without_changing_other_costs(self):
        selected = [self.item(), self.item()]
        excluded = self.item()
        response, query, request = self.post({'pk_values': [12, 14], 'train': '7.5'}, selected)
        self.assertEqual(response.status_code, 200)
        query.assert_called_once_with(pk__in=[12, 14])
        for item in selected:
            self.assertEqual(item.train_extra_cost_percentage, 7.5)
            self.assertEqual((item.extra_cost_percentage, item.sea_extra_cost_percentage,
                              item.air_extra_cost_percentage, item.express_extra_cost_percentage), (1, 2, 3, 4))
            self.assertIs(item.extra_data.request, request)
            item.save.assert_called_once()
        self.assertEqual(excluded.train_extra_cost_percentage, 4.5)
        excluded.save.assert_not_called()

    def test_bulk_accepts_numeric_and_string_zero(self):
        for value in (0, '0', '0.0'):
            with self.subTest(value=value):
                item = self.item()
                response, _, _ = self.post({'pk_values': [12], 'train': value}, [item])
                self.assertEqual(response.status_code, 200)
                self.assertEqual(item.train_extra_cost_percentage, 0)
                item.save.assert_called_once()

    def test_blank_or_missing_train_preserves_value_and_old_update(self):
        for value in ('', None):
            with self.subTest(value=value):
                item = self.item()
                response, _, _ = self.post({'pk_values': [12], 'train': value, 'sea': '8'}, [item])
                self.assertEqual(response.status_code, 200)
                self.assertEqual(item.train_extra_cost_percentage, 4.5)
                self.assertEqual(item.sea_extra_cost_percentage, '8')
        item = self.item()
        response, _, _ = self.post({'pk_values': [12], 'air': '9'}, [item])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(item.train_extra_cost_percentage, 4.5)
        self.assertEqual(item.air_extra_cost_percentage, '9')

    def test_invalid_train_values_are_rejected_before_writes(self):
        for value in ('invalid', 'NaN', 'Infinity', True):
            with self.subTest(value=value):
                item = self.item()
                response, query, _ = self.post({'pk_values': [12], 'train': value, 'sea': '8'}, [item])
                self.assertEqual(response.status_code, 400)
                query.assert_not_called()
                item.save.assert_not_called()

    def test_bulk_train_access(self):
        for user in (self.user(groups=('sales_user',)), self.user(authenticated=False)):
            item = self.item()
            response, query, _ = self.post({'pk_values': [12], 'train': 0}, [item], user)
            self.assertEqual(response.status_code, 403)
            query.assert_not_called()
        response, _, _ = self.post({'pk_values': [12], 'train': 2}, [self.item()], self.user(superuser=True))
        self.assertEqual(response.status_code, 200)

    def test_train_column_follows_cost_column_access_and_is_not_duplicated(self):
        view = SkuListDataTableView()
        base_columns = [dict(col) for col in view.column_defs]
        original_names = [col.get('name') for col in base_columns]
        for groups, superuser, allowed in ((('total_admin',), False, True), ((), True, True),
                                           (('sales_user',), False, False)):
            for mode in ('', 'package_weight_percentage'):
                request = self.factory.post('/inquiry/sku/list/datatable/', {'q': mode})
                request.user = self.user(groups, superuser)
                with patch.object(CustomAjaxDataTable, 'get_column_defs', return_value=base_columns):
                    columns = view.get_column_defs(request)
                names = [col.get('name') for col in columns]
                self.assertEqual(names.count('train_extra_cost_percentage'), int(allowed))
                if allowed:
                    self.assertIn('sea_extra_cost_percentage', names)
                    self.assertIn('express_extra_cost_percentage', names)
        self.assertEqual([col.get('name') for col in base_columns], original_names)


    def test_single_edit_train_field_follows_admin_and_workflow_access(self):
        for groups, superuser, workflow_access, disabled in (
            (('total_admin',), False, True, False),
            ((), True, True, False),
            (('sales_user',), False, True, True),
            (('total_admin',), False, False, True),
        ):
            with self.subTest(groups=groups, workflow_access=workflow_access):
                request = self.factory.post('/extra_data/item/update/12/')
                request.user = self.user(groups, superuser)
                constraint = {
                    'request': request, 'wf_access': workflow_access, 'form_state': 0,
                    'form_constraint': [{'read': [], 'hide': []}],
                    'formset_constraint': [[{'read': [], 'hide': []}]],
                }
                item = Item(part_number='TRAIN COST FORM TEST', train_extra_cost_percentage=4.5)
                form = SkuCreateForm(data={'train_extra_cost_percentage': '0'},
                                     instance=item, constraint=constraint)
                field = form.fields['train_extra_cost_percentage']
                self.assertEqual(field.disabled, disabled)
                self.assertFalse(field.required)
                self.assertEqual(field.clean('0'), 0.0)

    def test_filtered_average_is_returned_for_authorized_groups(self):
        for groups, allowed in ((('CEO',), True), (('total_admin',), True), (('sales_user',), False)):
            with self.subTest(groups=groups):
                view = SkuListDataTableView()
                request = self.factory.get('/inquiry/sku/list/datatable/', HTTP_ACCEPT='application/json')
                request.user = self.user(groups)
                request.REQUEST = request.GET
                queryset = Mock()
                queryset.count.return_value = 2
                queryset.values_list.return_value = [12, 14]
                queryset.aggregate.side_effect = lambda **kwargs: {key: 4.5 for key in kwargs}
                with patch.object(view, 'read_parameters', return_value={'length': 10, 'draw': 1, 'start': 0}), \
                     patch.object(view, 'get_initial_queryset', return_value=queryset), \
                     patch.object(view, 'optimize_queryset', return_value=queryset), \
                     patch.object(view, 'prepare_queryset', return_value=queryset), \
                     patch.object(view, 'get_response_dict', return_value={}), \
                     patch.object(view, 'footer_message', return_value=''), \
                     patch.object(view, 'toolbar_message', return_value=''), \
                     patch('core.views.Paginator'):
                    response = CustomAjaxDataTable.get(view, request)
                self.assertEqual(response.status_code, 200)
                data = json.loads(response.content)
                self.assertEqual(data['pk_values'], '12,14')
                self.assertEqual(data['count'], 2)
                self.assertIn('sea_avg', data['avg'])
                self.assertEqual('train_avg' in data['avg'], allowed)
                if allowed:
                    self.assertEqual(data['avg']['train_avg'], 4.5)
                    expression = queryset.aggregate.call_args.kwargs['train_avg']
                    self.assertEqual(expression.get_source_expressions()[0].get_source_expressions()[0].name,
                                     'train_extra_cost_percentage')
