"""Regression coverage for one-time cancellation approval on order saves."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase

from comments.forms import CommentsForm
from comments.models import Comments
from order.models import Order
from order.views import SafeOrderView


class OrderCancellationSaveTests(SimpleTestCase):
    def submit(self, new_comment=None, form_cancel=False):
        request = RequestFactory().post('/order/view/safe/42/', {'draft': ''})
        order = SimpleNamespace(
            pk=42, sales_admin_cancel=form_cancel, extra_data=SimpleNamespace(),
            pay_operator=None, buy_operator=None, save=Mock(),
            save_comment=Mock(return_value=new_comment),
        )
        view = SafeOrderView()
        view.request = request
        view.object = order
        view.auto_complete = Mock()
        view.check_version = Mock()
        view.get_form_kwargs = Mock()
        form = Mock(file_model=None)
        form.instance = order
        form.is_valid.return_value = True
        form.save.return_value = order
        view.get_form = Mock(return_value=form)
        view.submit_flow = Mock(return_value=None)
        view.get_success_url = Mock(return_value='/order/view/safe/42/')

        # The old implementation would find an historical approval on every save.
        with patch.object(Order.objects, 'filter') as historical_query, patch(
            'order.views.ContentType.objects.get_for_model',
            return_value=SimpleNamespace(pk=7),
        ):
            historical_query.return_value.order_by.return_value.first.return_value = order
            response = view.post(request)
            historical_query.assert_not_called()
        self.assertEqual(response.status_code, 302)
        order.save_comment.assert_called_once_with(request, CommentsForm)
        view.submit_flow.assert_called_once_with(is_new=False)
        return order.sales_admin_cancel

    def comment(self, title='T', **overrides):
        fields = dict(pk=1, comment_title=title, is_deleted=False,
                      object_id=42, content_type_id=7)
        fields.update(overrides)
        return SimpleNamespace(**fields)

    def test_historical_approval_does_not_recancel_after_manual_clear(self):
        self.assertFalse(self.submit(form_cancel=False))
        self.assertFalse(self.submit(form_cancel=False))

    def test_new_approval_activates_cancellation(self):
        self.assertTrue(self.submit(self.comment()))

    def test_other_comments_do_not_cancel_or_uncancel(self):
        for title in ('O', 'U', 'V', 'R'):
            for current in (False, True):
                with self.subTest(title=title, current=current):
                    self.assertEqual(self.submit(self.comment(title), current), current)

    def test_no_comment_preserves_manual_cancellation(self):
        self.assertTrue(self.submit(form_cancel=True))

    def test_unpersisted_deleted_or_unrelated_approval_is_ignored(self):
        for overrides in ({'pk': None}, {'is_deleted': True},
                          {'object_id': 43}, {'content_type_id': 8}):
            with self.subTest(overrides=overrides):
                self.assertFalse(self.submit(self.comment(**overrides)))


class SaveCommentReturnTests(SimpleTestCase):
    def setUp(self):
        self.order = Order(pk=42)
        self.factory = RequestFactory()
        self.ct = SimpleNamespace(pk=7)
        self.form_class = Mock()
        self.form = self.form_class.return_value
        self.form.instance.extra_data = SimpleNamespace()
        self.comment = Mock(pk=99, comment_title='T', for_sku=False, for_customer=False)

    def request(self, content=''):
        request = self.factory.post('/order/view/safe/42/', {
            'order__order__7__42-comment_title': 'T',
            'order__order__7__42-comment_content': content,
        })
        request.user = Mock()
        return request

    def test_valid_form_returns_exact_saved_comment(self):
        self.form.is_valid.return_value = True
        self.form.save.return_value = self.comment
        with patch('core.models.ContentType.objects.get_for_model', return_value=self.ct):
            result = self.order.save_comment(self.request('approved'), self.form_class)
        self.assertIs(result, self.comment)
        self.comment.save.assert_called_once()
        self.comment.save_image.assert_called_once()
        self.comment.save_file.assert_called_once()

    def test_fallback_returns_exact_created_comment(self):
        self.form.is_valid.return_value = False
        with patch('core.models.ContentType.objects.get_for_model', return_value=self.ct), patch.object(
            Comments.objects, 'create', return_value=self.comment,
        ) as create:
            result = self.order.save_comment(self.request('approved'), self.form_class)
        self.assertIs(result, self.comment)
        self.assertEqual(create.call_args.kwargs['comment_title'], 'T')
        self.assertEqual(create.call_args.kwargs['object_id'], 42)
        self.comment.save_image.assert_called_once()
        self.comment.save_file.assert_called_once()

    def test_no_saved_comment_returns_none(self):
        self.form.is_valid.return_value = False
        with patch('core.models.ContentType.objects.get_for_model', return_value=self.ct), patch.object(
            Comments.objects, 'create',
        ) as create:
            result = self.order.save_comment(self.request(), self.form_class)
        self.assertIsNone(result)
        create.assert_not_called()
