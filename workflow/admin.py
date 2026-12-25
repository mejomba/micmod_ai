from django import forms
from django.contrib import admin
from django.core.exceptions import PermissionDenied

from core.allocation_access import protected_allocation_workflow

from .models import WorkFlow, FlowAdminGroup

class WorkFlowAdminForm(forms.ModelForm):
    class Meta:
        model = WorkFlow
        fields = '__all__'

    def clean_content_type(self):
        content_type = self.cleaned_data['content_type']
        if protected_allocation_workflow(content_type):
            raise forms.ValidationError('Use the portal to change Packing or Order workflow.')
        return content_type


@admin.register(WorkFlow)
class WorkFlowAdmin(admin.ModelAdmin):
    form = WorkFlowAdminForm

    def has_change_permission(self, request, obj=None):
        return (not (obj and protected_allocation_workflow(obj.content_type))
                and super().has_change_permission(request, obj))

    def has_delete_permission(self, request, obj=None):
        return (not (obj and protected_allocation_workflow(obj.content_type))
                and super().has_delete_permission(request, obj))

    def delete_queryset(self, request, queryset):
        if queryset.filter(content_type__app_label='order', content_type__model__in=('packing', 'order')).exists():
            raise PermissionDenied('Packing and Order workflow history is protected.')
        return super().delete_queryset(request, queryset)
# admin.site.register(WorkFlowAction)


class FlowAdminGroupAdmin(admin.ModelAdmin):
    list_display = ['group_name', 'group_rel', 'groups_child']

    # @staticmethod
    # def this_group_admin(obj):
    #     return " | ".join([u.username for u in obj.user_rel.all()])

    @staticmethod
    def groups_child(obj):
        return " | ".join([g.name for g in obj.group_child.all()])


admin.site.register(FlowAdminGroup, FlowAdminGroupAdmin)
