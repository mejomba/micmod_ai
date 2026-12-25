# your_app/signals.py
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from .models import Order, PackingComment
from .packing_attachments import remove_comment_files


@receiver(post_delete, sender=PackingComment, dispatch_uid='order.packingcomment.remove_files')
def delete_packing_comment_files(sender, instance, using, **kwargs):
    remove_comment_files(instance, using)


# @receiver(post_save, sender=Order, dispatch_uid='order.order.order_post_save')
# def order_post_save(sender, instance: Order, created, **kwargs):
#     if created:
        # print("Order created:", instance.id)
    # else:
        # print("Order updated:", instance.id)
        # if instance.sepidar_wh_code == 2:
        #     pass
