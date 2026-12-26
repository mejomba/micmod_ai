from rest_framework import serializers
from .models import Order
from .order_list_access import MAC_PRIVATE_FIELDS, is_mac_price_viewer, order_price_values
from core.serializers import CustomFieldModelSerializer


def visible_api_orders(queryset, user):
    if is_mac_price_viewer(user):
        from .gio_planning import order_access_scope

        return queryset.filter(pk__in=order_access_scope(user), is_deleted=False).select_related('currency')
    return queryset


class OrderSerializer(CustomFieldModelSerializer):
    get_workflow_state_list = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        if request and is_mac_price_viewer(request.user):
            for field in MAC_PRIVATE_FIELDS | {'price'}:
                data.pop(field, None)
            if 'price_mac' in self.fields:
                data.update(order_price_values(instance))
        return data

    def get_workflow_state_list(self, obj):
        return ["پیش نویس", "تایید مدیر فروش", "تایید بازرگانی", "تایید مهندس", "ارسال به تامین کننده",
                "تایید تامین کننده", "تایید نهایی بازرگانی", "پرداخت / PACKING / GIO", "مرحله نهایی"]