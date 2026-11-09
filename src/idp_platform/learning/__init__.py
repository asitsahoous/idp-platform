"""Tenant-scoped continual learning overlays for document types and elements.

Pinned domain packs stay immutable. Corrections become runtime overlays only after
an explicit promote step (the analogue of governed approval + ACTIVE).
"""

from idp_platform.learning.loop import ContinualLearningLoop
from idp_platform.learning.overlays import OverlayRegistry, overlay_digest_for, overlay_markers_for, tenant_scope

__all__ = [
    "ContinualLearningLoop",
    "OverlayRegistry",
    "overlay_digest_for",
    "overlay_markers_for",
    "tenant_scope",
]
