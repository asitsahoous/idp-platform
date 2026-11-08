"""Optional live-model routing overlay. Pack JSON stays fixture-default."""

from __future__ import annotations

from idp_platform.config import Settings
from idp_platform.evaluation.routing import RoutingProfile


def overlay_live_model_routing(
    profile: RoutingProfile,
    document_type_id: str,
    settings: Settings,
) -> RoutingProfile:
    """Raise budget/tier for one document type when the live-routing flag is on.

    Shipped routing_profile.json files keep max_document_budget_units=0 so
    default tests stay on the fixture path. Enabling the flag is an explicit
    pin change: intake and the worker must apply the same overlay.
    """
    if not settings.live_model_routing:
        return profile
    if document_type_id != settings.live_model_routing_document_type:
        return profile
    return RoutingProfile(
        profile_version=profile.profile_version,
        baseline_tier=settings.live_model_routing_baseline_tier,
        max_document_budget_units=settings.live_model_routing_budget_units,
        field_consequence_class=profile.field_consequence_class,
    )
