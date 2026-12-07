"""Saved-view records must never be reached through legacy model-name APIs."""
from django.apps import apps
from django.core.exceptions import FieldDoesNotExist, PermissionDenied

PRIVATE_LABELS = frozenset(("core.savedfilter", "core.savedfilterpagestate", "core.savedfilter_recipients"))


def guard_saved_model(model):
    if model is not None and getattr(getattr(model, "_meta", None), "label_lower", "") in PRIVATE_LABELS:
        raise PermissionDenied("Saved filters require the owner-scoped API.")
    return model


def public_model(*args, **kwargs):
    # Deny private labels before model lookup, including auto-created through
    # table names which need not be resolvable via every registry implementation.
    app = kwargs.get("app_label", args[0] if args else None)
    name = kwargs.get("model_name", args[1] if len(args) > 1 else None)
    if isinstance(app, str):
        label = app + "." + name if isinstance(name, str) else app
        if label.lower() in PRIVATE_LABELS:
            raise PermissionDenied("Saved filters require the owner-scoped API.")
    return guard_saved_model(apps.get_model(*args, **kwargs))


def guard_saved_model_path(model, path):
    """Stop explicit ORM relation traversal to private records, including hidden reverse relations."""
    for part in path.split("__"):
        guard_saved_model(model)
        if model is None:
            break
        try:
            field = model._meta.pk if part == "pk" else model._meta.get_field(part)
        except FieldDoesNotExist:
            break  # preserve legacy errors, annotations and JSON lookups for other models
        model = getattr(field, "related_model", None)
        guard_saved_model(model)
