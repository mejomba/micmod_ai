from django.contrib import admin

from order.models import Order, OrderOrder, OrderPayment, OrderPaymentItem, Packing, PackingItem, GIO, GIOItem, ACNT, PackingSepidarTransfer, PackingSepidarTransferItem

# Register your models here.
admin.site.register([Order, OrderOrder, OrderPayment, OrderPaymentItem])


class OperationalDocumentAdmin(admin.ModelAdmin):
    """Keep metadata editable, with lifecycle operations in the portal."""
    readonly_fields = ('is_deleted', 'last_work_flow')

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not change:
            return super().save_model(request, obj, form, change)
        # A concurrent portal change must not be overwritten by an admin
        # ModelForm saving fields it did not edit.
        fields = {field.name for field in obj._meta.concrete_fields}
        obj.save(update_fields=fields.intersection(form.changed_data) - set(self.readonly_fields))


@admin.register(Packing)
class PackingAdmin(OperationalDocumentAdmin):
    readonly_fields = (*OperationalDocumentAdmin.readonly_fields, 'sepidar_wh_to_wh')


@admin.register(GIO)
class GIOAdmin(OperationalDocumentAdmin):
    readonly_fields = (
        *OperationalDocumentAdmin.readonly_fields, 'manual_weight_kg',
        'sepidar_buy_factor_response_json', 'sepidar_inventory_receipt_response_json',
    )


class AllocationRowAdmin(OperationalDocumentAdmin):
    def has_add_permission(self, request):
        return False


@admin.register(PackingItem)
class PackingItemAdmin(AllocationRowAdmin):
    readonly_fields = (
        *AllocationRowAdmin.readonly_fields, 'packing', 'order', 'quantity',
        'wh_destination', 'wh_receipt_quantity', 'ruined_quantity',
    )


@admin.register(GIOItem)
class GIOItemAdmin(AllocationRowAdmin):
    readonly_fields = (*AllocationRowAdmin.readonly_fields, 'gio', 'order', 'quantity')


class ACNTAdmin(admin.ModelAdmin):
    readonly_fields = ('last_work_flow',)  # فیلدهای فقط خواندنی


admin.site.register(ACNT, ACNTAdmin)


class PackingSepidarTransferItemInline(admin.TabularInline):
    model = PackingSepidarTransferItem
    extra = 0
    can_delete = False
    readonly_fields = ('packing_item', 'item_ref', 'quantity')

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(PackingSepidarTransfer)
class PackingSepidarTransferAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'packing', 'transfer_type', 'source_stock_ref',
        'destination_stock_ref', 'status', 'delivery_number',
        'receipt_number', 'attempt_count', 'sent_at',
    )
    list_filter = ('status', 'transfer_type', 'destination_stock_ref')
    search_fields = ('packing__id', 'delivery_number', 'receipt_number')
    readonly_fields = (
        'packing', 'transfer_type', 'source_stock_ref', 'destination_stock_ref',
        'status', 'delivery_id', 'delivery_number', 'receipt_id',
        'receipt_number', 'attempt_count', 'sent_at', 'last_error',
        'request_payload', 'response_payload',
    )
    inlines = (PackingSepidarTransferItemInline,)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
