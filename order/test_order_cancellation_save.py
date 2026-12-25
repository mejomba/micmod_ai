"""Regression coverage for one-time cancellation approval on order saves."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from comments.forms import CommentsForm
from comments.models import Comments
from order.models import Order
from order.views import SafeOrderView


@override_settings(WORKFLOW_SCHEDULING_AUTO_ENABLED=False)
class OrderCancellationSaveTests(TestCase):
    def setUp(self):
        self.actor = get_user_model().objects.create_user(username='cancel-save')
        self.order = Order.objects.create(creator_user=self.actor, quantity=1)
        self.content_type = ContentType.objects.get_for_model(Order)

    def submit(self, new_comment=None, form_cancel=False):
        url = reverse('order:order.view.safe', args=[self.order.pk])
        request = RequestFactory().post(url, {'draft': '', 'last_version': self.order.version})
        request.user = self.actor
        view = SafeOrderView()
        view.request = request
        view.object = self.order
        view.auto_complete = Mock()
        view.get_form_kwargs = Mock()
        view.submit_flow = Mock(return_value=None)

        def bind_form():
            # Bind to the instance reloaded under the production row lock.
            self.assertIsNot(view.object, self.order)
            self.assertEqual(view.object.pk, self.order.pk)
            form = Mock(file_model=None, instance=view.object)
            form.is_valid.return_value = True
            form.instance.sales_admin_cancel = form_cancel
            form.save.return_value = form.instance
            return form

        view.get_form = Mock(side_effect=bind_form)
        with (
            patch.object(Order.objects, 'select_for_update', wraps=Order.objects.select_for_update) as lock,
            patch.object(Order.objects, 'filter') as historical_query,
            patch.object(Order, 'save_comment', autospec=True, return_value=new_comment) as save_comment,
        ):
            historical_query.return_value.order_by.return_value.first.return_value = self.order
            response = view.post(request)
            lock.assert_called_once_with()
            historical_query.assert_not_called()
        self.assertEqual(response.status_code, 302)
        save_comment.assert_called_once_with(view.object, request, CommentsForm)
        view.submit_flow.assert_called_once_with(is_new=False)
        self.order.refresh_from_db()
        self.assertEqual(self.order.sales_admin_cancel, view.object.sales_admin_cancel)
        return self.order.sales_admin_cancel

    def comment(self, title='T', **overrides):
        fields = dict(comment_title=title, is_deleted=False, object_id=self.order.pk,
                      content_type_id=self.content_type.pk, creator_user=self.actor)
        fields.update(overrides)
        comment = Comments(**fields)
        if 'pk' not in overrides:
            Comments.objects.bulk_create([comment])
        return comment

    def test_historical_approval_does_not_recancel_after_manual_clear(self):
        approval = self.comment()
        self.assertTrue(self.submit(approval))
        self.assertFalse(self.submit(form_cancel=False))
        self.assertFalse(self.submit(form_cancel=False))
        self.assertTrue(Comments.objects.filter(pk=approval.pk, comment_title='T').exists())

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
                          {'object_id': self.order.pk + 1},
                          {'content_type_id': ContentType.objects.get_for_model(Comments).pk}):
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
