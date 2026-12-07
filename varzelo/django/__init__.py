"""Django integration: INSTALLED_APPS += ["varzelo.django"].

widget_passed and widget_token_valid are imported lazily so that listing the
app in INSTALLED_APPS never imports Django models or settings early."""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .widget import widget_passed, widget_token_valid

__all__ = ["widget_passed", "widget_token_valid"]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from . import widget

        return getattr(widget, name)
    raise AttributeError(name)
