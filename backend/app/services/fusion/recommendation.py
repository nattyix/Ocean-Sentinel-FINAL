"""Rule-based Recommendation Engine.

Maps risk tier + which specific modules are driving that risk into
operator-facing actions, each explicitly linked to the evidence that
produced it (per the Sprint 4 spec: "each recommendation should be
linked to the contributing AI evidence").

Rule-based rather than learned for the same reason as the fusion weights
and risk thresholds: no labeled data exists mapping (risk state) ->
(correct operator action), and fabricating that mapping would be
indefensible. This is a transparent decision table, not a black box.
"""

from __future__ import annotations

from app.schemas.fusion import MaritimeRisk, ModuleContribution, ModuleName, Recommendation

_HIGH_RISK_THRESHOLD = (
    0.6  # per-module risk_score above which that module is "driving" the assessment
)


def build_recommendations(
    contributions: list[ModuleContribution], overall_risk: MaritimeRisk
) -> list[Recommendation]:
    recommendations: list[Recommendation] = []
    by_module = {c.module: c for c in contributions}

    def is_elevated(module: ModuleName) -> bool:
        c = by_module.get(module)
        return bool(
            c and c.available and c.risk_score is not None and c.risk_score >= _HIGH_RISK_THRESHOLD
        )

    wave_elevated = is_elevated(ModuleName.WAVE)
    cv_elevated = is_elevated(ModuleName.CV)
    geomagnetic_elevated = is_elevated(ModuleName.GEOMAGNETIC)
    comm_elevated = is_elevated(ModuleName.COMMUNICATION)

    if overall_risk in (MaritimeRisk.HIGH, MaritimeRisk.CRITICAL) and (
        wave_elevated or cv_elevated
    ):
        recommendations.append(
            Recommendation(
                action="Avoid current route",
                linked_evidence=[
                    e for e, flag in [("wave", wave_elevated), ("cv", cv_elevated)] if flag
                ],
                priority="urgent",
            )
        )

    if wave_elevated:
        recommendations.append(
            Recommendation(
                action="Monitor wave conditions", linked_evidence=["wave"], priority="advisory"
            )
        )

    if comm_elevated:
        recommendations.append(
            Recommendation(
                action="Increase communication checks",
                linked_evidence=["communication"],
                priority="advisory",
            )
        )

    if geomagnetic_elevated:
        recommendations.append(
            Recommendation(
                action="Verify navigation instruments",
                linked_evidence=["geomagnetic"],
                priority="advisory",
            )
        )

    if overall_risk == MaritimeRisk.CRITICAL:
        recommendations.append(
            Recommendation(
                action="Issue warning to nearby vessels",
                linked_evidence=[c.module.value for c in contributions if c.available],
                priority="urgent",
            )
        )

    unavailable = [c.module.value for c in contributions if not c.available]
    if unavailable:
        recommendations.append(
            Recommendation(
                action=f"Restore sensor input for: {', '.join(unavailable)}",
                linked_evidence=unavailable,
                priority="info",
            )
        )

    if not recommendations:
        recommendations.append(
            Recommendation(action="Continue normal operations", linked_evidence=[], priority="info")
        )

    return recommendations
