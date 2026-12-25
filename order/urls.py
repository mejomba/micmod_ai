from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views
from .views import PaymentView, PaymentListView, PaymentDataTableListView, PaymentItemView, \
    PaymentItemDataTableListView, OrderAndSepidar, OrderOfFactor, other_available_orders, get_order_order, ACNTView, \
    ACNTListView, ACNTDataTableListView, QuickGIODataTableListView, QuickGIOView, payment_item_from_load, \
    QuickPackingView, QuickPackingDataTableListView

from .views import CustomerRequestOrderViewSet
from .select2 import order_select2_search
from .packing_sepidar_views import packing_sepidar_preview, packing_sepidar_send
from .packing_comments import packing_comment_view
from .packing_proposal_views import packing_proposal_action, packing_proposal_search
from .packing_transport_schedule import PackingTransportScheduleView
from .gio_weight_views import update_gio_weight
from .datatable_export import order_datatable_export
from .scheduling_center_views import scheduling_center
from .scheduling_center_saved import saved_view_action
from .scheduling_dashboard_views import scheduling_dashboard


router = DefaultRouter()
router.register(r'customer-request-order', CustomerRequestOrderViewSet, basename='customer-order')


app_name = 'order'
urlpatterns = [
    path('scheduling-center/', scheduling_center, name='scheduling.center'),
    path('scheduling-center/saved-views/', saved_view_action, name='scheduling.saved_views'),
    path('scheduling-dashboard/', scheduling_dashboard, name='scheduling.dashboard'),
    path('', include(router.urls)),
    #  order
    path('view/', views.OrderView.as_view(), name='order.view'),
    path('view/safe/', views.SafeOrderView.as_view(), name='order.view.safe'),
    path('view/safe/<int:pk>/', views.SafeOrderView.as_view(), name='order.view.safe'),
    path('bazar/buy_factor/view/', views.BazarBuyFactorView.as_view(), name='bazar_buyfactor.view'),
    path('new_bazar/buy_factor/view/', views.NewBazarBuyFactorView.as_view(), name='new_bazar_buyfactor.view'),
    # path('trade/buy_factor/view/', views.TradeBuyFactorView.as_view(), name='trade_buy_factor_order.view'),
    path('view/<int:pk>/', views.OrderView.as_view(), name='order.view'),
    path('bazar/view/', views.BazarOrderView.as_view(), name='bazar.order.view'),
    path('bazar/view/<int:pk>/', views.BazarOrderView.as_view(), name='bazar.order.view'),
    path('bazar/list/', views.BazarOrderListView.as_view(), name='bazar.order.list'),
    path('list/', views.OrderListView.as_view(), name='order.list'),
    path('list/action/', views.OrderAction.as_view(), name='order.list.action'),
    path('list/datatable/', views.OrderDataTableListView.as_view(), name='order.list.datatable'),
    path('list/trade-excel/', views.trade_order_excel, name='order.list.trade_excel'),
    path('list/export/', order_datatable_export, name='order.list.export'),
    path('bazar/list/datatable/buy_factor/', views.BazarOrderForBuyFactorDataTableListView.as_view(), name='bazar.order.for.buyfactor.list.datatable'),
    path('bazar/list/datatable/', views.BazarOrderDataTableListView.as_view(), name='bazar.order.list.datatable'),
    path('new_bazar/list/datatable/', views.NewBazarOrderDataTableListView.as_view(), name='new_bazar_order.list.datatable'),
    # path('trade/list/datatable/', views.TradeOrderDataTableListView.as_view(), name='trade_order.list.datatable'),
    path('ajax/order_order/add/', views.ajax_order_order_add, name='order_order.add'),
    path("select2/<str:key>/", order_select2_search, name="order.select2-search"),

    #  packing
    path('packing/view/', views.PackingView.as_view(), name='packing.view'),
    path('packing/view/<int:pk>/', views.PackingView.as_view(), name='packing.update'),
    path('packing/list/', views.PackingListView.as_view(), name='packing.list'),
    path('packing/list/datatable/', views.PackingDataTableListView.as_view(), name='packing.list.datatable'),
    path('packing/transport-schedule/', PackingTransportScheduleView.as_view(), name='packing.transport_schedule'),

     # quick packing
    path('quick_packing/', QuickPackingView.as_view(), name='quick_packing'),
    path('quick_packing/<int:pk>/', QuickPackingView.as_view(), name='quick_packing'),
    path('quick_packing_datatable/', QuickPackingDataTableListView.as_view(), name='quick_packing.datatable'),
    path('quick_packing/planning/', views.packing_planning, name='quick_packing.planning'),
    path('quick_packing/proposals/orders/', packing_proposal_search, name='packing_proposal_search'),
    path('quick_packing/<int:pk>/comments/<str:kind>/<int:target_id>/', packing_comment_view, name='packing_comments'),
    path('quick_packing/<int:pk>/proposals/orders/', packing_proposal_search, name='packing_proposal_search'),
    path('quick_packing/<int:pk>/proposals/', packing_proposal_action, name='packing_proposal_action'),

    path('quick_packing/<int:pk>/sepidar/preview/', packing_sepidar_preview, name='packing_sepidar_preview'),
    path('quick_packing/<int:pk>/sepidar/send/', packing_sepidar_send, name='packing_sepidar_send'),

    #  packingitem
    path('packingitem/view/', views.packing_list_form.as_view(), name='packingitem.view'),
    path('packingitem/update/<int:pk>/', views.packing_list_form.as_view(), name='packingitem.update'),

    #  GIO
    path('gio/view/', views.GIOView.as_view(), name='gio.view'),
    path('gio/view/<int:pk>/', views.GIOView.as_view(), name='gio.update'),
    path('gio/list/', views.GIOListView.as_view(), name='gio.list'),
    path('gio/list/datatable/', views.GIODataTableListView.as_view(), name='gio.list.datatable'),

    #  quick gio
    path('quick_gio/planning/', views.gio_planning, name='quick_gio.planning'),
    path('quick_gio/consolidation/', views.consolidation, {'mode':'gio'}, name='quick_gio.consolidation'),
    path('quick_packing/consolidation/', views.consolidation, {'mode':'packing'}, name='quick_packing.consolidation'),
    path('quick_gio/', QuickGIOView.as_view(), name='quick_gio'),
    path('quick_gio/<int:pk>/', QuickGIOView.as_view(), name='quick_gio'),
    path('quick_gio/<int:pk>/weight/', update_gio_weight, name='gio.weight'),
    path('quick_gio_datatable/', QuickGIODataTableListView.as_view(), name='quick_gio.datatable'),

    #  gioitem
    path('gioitem/view/', views.GIOItemView.as_view(), name='gioitem.view'),
    path('gioitem/update/<int:pk>/', views.GIOItemView.as_view(), name='gioitem.update'),

    #  order payment
    path('payment/view/', PaymentView.as_view(), name='order.payment.view'),
    path('payment/view/<int:pk>/', PaymentView.as_view(), name='order.payment.update'),
    path('payment/list/', PaymentListView.as_view(), name='order.payment.list'),
    path('payment/list/datatable/', PaymentDataTableListView.as_view(), name='order.payment.list.datatable'),
    path('payment_item/list/datatable/', PaymentItemDataTableListView.as_view(), name='order.payment_item.list.datatable'),

    #  order paymentitem
    path('paymentitem/view/', PaymentItemView.as_view(), name='order.paymentitem.view'),
    path('paymentitem/update/<int:pk>/', PaymentItemView.as_view(), name='order.paymentitem.update'),
    path('paymentitem/from-load/<str:vendor>/', payment_item_from_load, name='order.paymentitem.from.load'),

    #  ACNT
    path('acnt/view/', ACNTView.as_view(), name='acnt.view'),
    path('acnt/view/<int:pk>/', ACNTView.as_view(), name='acnt.update'),
    path('acnt/list/', ACNTListView.as_view(), name='acnt.list'),
    path('acnt/list/datatable/', ACNTDataTableListView.as_view(), name='acnt.list.datatable'),
    # path('payment_item/list/datatable/', PaymentItemDataTableListView.as_view(), name='order.payment_item.list.datatable'),

    # path('ajax/submit_buy_factor/', OrderAndSepidar.as_view(), name='submit_buy_factor'),
    path('ajax/order_and_sepidar/', OrderAndSepidar.as_view(), name='order_and_sepidar'),

    path('order_of_factor/<str:pk>/', OrderOfFactor.as_view(), name='order_of_factor'),

    path('other_available_orders/<int:main_order_pk>/', other_available_orders, name='other_available_orders'),
    path('get_order_order/<str:order_pk>/', get_order_order, name='get_order_order'),
    path('get_wh_reserve_order/', views.get_wh_reserve_order, name='get_wh_reserve_order'),
    path('wh_packing_view/', views.wh_packing_view, name='wh_packing_view'),
    path('wh_packing_view/<int:sepidar_buy_factor_id>/', views.wh_packing_view, name='wh_packing_view'),
    path('wh_packing_view/<int:sepidar_buy_factor_id>/new/', views.wh_packing_view2, name='wh_packing_view.new'),
    path('portal_reserve/<int:sku>/', views.portal_reserve_, name='portal_reserve_'),
    path('expert_list_api/', views.expert_list_api, name='expert_list_api'),
    path('my_orders/', views.my_orders, name='my_orders'),
]
