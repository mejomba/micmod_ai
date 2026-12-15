"""Regression coverage for the Train item-cost management screens."""
import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase

from core.views import CustomAjaxDataTable
from extra_data.views import ItemListUpdate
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
        original_names = [col['name'] for col in base_columns]
        for groups, superuser, allowed in ((('total_admin',), False, True), ((), True, True),
                                           (('sales_user',), False, False)):
            for mode in ('', 'package_weight_percentage'):
                request = self.factory.post('/inquiry/sku/list/datatable/', {'q': mode})
                request.user = self.user(groups, superuser)
                with patch.object(CustomAjaxDataTable, 'get_column_defs', return_value=base_columns):
                    columns = view.get_column_defs(request)
                names = [col['name'] for col in columns]
                self.assertEqual(names.count('train_extra_cost_percentage'), int(allowed))
                if allowed:
                    self.assertIn('sea_extra_cost_percentage', names)
                    self.assertIn('express_extra_cost_percentage', names)
        self.assertEqual([col['name'] for col in base_columns], original_names)
