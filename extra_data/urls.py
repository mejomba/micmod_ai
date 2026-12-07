from django.urls import path, include

from . import views
from .views import (AccountingUserView, AccountingUserDatatableView,
                    CustomerGroupUserView, CustomerGroupUserDatatableView, ItemViewSet)
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register(r'items', ItemViewSet, basename='item')

app_name = 'extra_data'
urlpatterns = [
    path('', include(router.urls)),
    path('item/create/', views.SkuCreateView.as_view(), name='sku.create'),
    path('item/list/', views.SkuListView.as_view(), name='sku.list'),
    path('item/update/<int:pk>/', views.SkuUpdateView.as_view(), name='sku.update'),
    path('item/view/<int:pk>/', views.SkuRelatedView.as_view(), name='sku.view-related'),

    path('item_weight/view/', views.ItemWeightUpdateView.as_view(), name='item_weight.list'),
    path('item_weight/view/<int:pk>/', views.ItemWeightUpdateView.as_view(), name='item_weight.update'),
    path('item_weight_list_datatable/', views.ItemWeightDataTableView.as_view(), name='item_weight.list.datatable'),

    path('item/list/json/', views.item_list_json, name='item_list.json'),
    path('item/list/update/', views.ItemListUpdate.as_view(), name='item_list.update'),

#     path('item/not/confirm/list', views.ItemNotConfirmedListView.as_view(), name='item.not-confirm.list')


    path('purchasegroup/update/<int:pk>/', views.PurchaseGroupView.as_view(), name='purchase_group.update'),
    path('purchasegroup/list/', views.PurchaseGroupListView.as_view(), name='purchase_group.list'),
    path('purchasegroup/datatable/', views.PurchaseGroupDataTableView.as_view(), name='purchase_group.datatable'),

    path('ajax/update_from_sepidar/', views.ajax_update_from_sepidar, name='update_from_sepidar'),

    path('hs/create/', views.HsView.as_view(), name='hs.create'),
    path('hs/update/<int:pk>/', views.HsView.as_view(), name='hs.update'),
    path('hs/list/', views.HsListView.as_view(), name='hs.list'),
    path('hs/datatable/', views.HsDataTableView.as_view(), name='hs.datatable'),

    path('customer/create/', views.CustomerView.as_view(), name='customer.create'),
    path('customer/update/<int:pk>/', views.CustomerView.as_view(), name='customer.update'),
    path('customer/list/', views.CustomerListView.as_view(), name='customer.list'),
    path('customer/datatable/', views.CustomerDataTableView.as_view(), name='customer.datatable'),

    path('customer/document/create/', views.CustomerDocumentView.as_view(), name='customer_document.create'),
    path('customer/document/update/<int:pk>/', views.CustomerDocumentView.as_view(), name='customer_document.update'),

    path('customer/change_marketer/create/', views.CustomerChangeMarketerView.as_view(), name='customer_change_marketer.create'),
    path('customer/change_marketer/update/<int:pk>/', views.CustomerChangeMarketerView.as_view(), name='customer_change_marketer.update'),

    path('customer/expert/create/', views.CustomerExpertView.as_view(), name='customer_expert.create'),
    path('customer/expert/update/<int:pk>/', views.CustomerExpertView.as_view(), name='customer_expert.update'),

    path('customer/contract/create/', views.CustomerContractView.as_view(), name='customer_contract.create'),
    path('customer/contract/update/<int:pk>/', views.CustomerContractView.as_view(), name='customer_contract.update'),
    path('customer/sepidar/insert/<int:pk>/', views.CustomerSepidarInsertView.as_view(), name='customer_sepidar.insert'),

    path('customer/address/create/', views.CustomerAddressView.as_view(), name='customer_address.create'),
    path('customer/address/update/<int:pk>/', views.CustomerAddressView.as_view(), name='customer_address.update'),

    path('item_package/list_or_create/', views.ItemPackageView.as_view(), name='item_package_list_or_create.view'),
    path('item_package/list_or_create/<int:pk>/', views.ItemPackageView.as_view(), name='item_package_list_or_create.update'),
    path('item_package/datatable/', views.ItemPackageDatatableView.as_view(), name='item_package.datatable'),
    path('item_package_weight/', views.ItemPackageWeightSearchView.as_view(), name='item_package_weight.search'),


    # path('read/customer/debts/from/sheet', views.ReadCustomerDebtsFromSheet.as_view(), name='read_customer_debts_from_sheet'),

    path('accounting_user/', AccountingUserView.as_view(), name='accounting_user'),
    path('accounting_user/<int:pk>/', AccountingUserView.as_view(), name='accounting_user.update'),
    path('accounting_user/datatable/', AccountingUserDatatableView.as_view(), name='accounting_user.datatable'),

    path('customer_group_user/', CustomerGroupUserView.as_view(), name='customer_group_user'),
    path('customer_group_user/<int:pk>/', CustomerGroupUserView.as_view(), name='customer_group_user.update'),
    path('customer_group_user/datatable/', CustomerGroupUserDatatableView.as_view(), name='customer_group_user.datatable'),
    path('get_customer_dax/<int:customer_id>', views.get_customer_dax, name='get_customer_dax'),

    path('item/image_and_datasheet/<str:skus>/', views.ItemFromProductView.as_view(), name='image_and_datasheet'),
    path('websoket/', views.websoket, name='websoket'),
    path('item/qty_str/<int:sepidar_id_0>/', views.qty_str, name='qty.str'),
]


from extra_data.views import export_negative_portal_reserve

urlpatterns += [
    path(
        'export-negative-portal-reserve/',
        export_negative_portal_reserve,
        name='export_negative_portal_reserve',
    ),
]