"""Explainable Fusion reasoning.

Builds human-readable explanations directly from normalized module outputs,
the actual fusion contribution percentages, and the cross-modal consistency
diagnostic.

The explanation layer does not perform or modify fusion calculations.
"""

from __future__ import annotations

from app.schemas.fusion import (
    FusionConsistency,
    MaritimeRisk,
    ModuleContribution,
    ModuleName,
)


def _display_name(module: ModuleName) -> str:
    """Return a human-readable module name."""
    if module == ModuleName.CV:
        return "CV"

    return module.value.replace("_", " ").title()


def build_reasoning(
    contributions: list[ModuleContribution],
    overall_risk: MaritimeRisk,
    contributing_factors: dict[str, float] | None = None,
    consistency: FusionConsistency | None = None,
) -> list[str]:
    """Build an evidence-traceable explanation of the fusion result.

    Every module-level statement is derived from the module's normalized
    contribution. Fusion contribution percentages come directly from the
    existing weighted-confidence fusion engine.
    """
    reasoning: list[str] = []

    factors = contributing_factors or {}

    # ------------------------------------------------------------------
    # 1. Explain every module.
    # ------------------------------------------------------------------
    for contribution in contributions:
        display_name = _display_name(contribution.module)
        module_key = contribution.module.value

        if not contribution.available:
            reason = contribution.unavailable_reason or "no usable output"
            reasoning.append(
                f"{display_name}: unavailable ({reason})."
            )
            continue

        preliminary_note = (
            " [preliminary model]"
            if contribution.is_preliminary
            else ""
        )

        # Preserve the original model-derived explanation.
        summary = contribution.raw_summary.strip()

        if summary:
            sentence = f"{summary}{preliminary_note}."
        else:
            sentence = f"{display_name}: available{preliminary_note}."

        reasoning.append(sentence)

        # Add normalized risk and confidence where available.
        if contribution.risk_score is not None:
            risk_text = f"{contribution.risk_score:.2f}"

            if contribution.confidence is not None:
                confidence_text = f"{contribution.confidence:.0%}"
                reasoning.append(
                    f"{display_name}: normalized risk score {risk_text} "
                    f"with {confidence_text} confidence."
                )
            else:
                reasoning.append(
                    f"{display_name}: normalized risk score {risk_text}."
                )

        # Use the actual contribution percentage calculated by the
        # weighted-confidence fusion engine.
        if module_key in factors:
            reasoning.append(
                f"{display_name}: contributed {factors[module_key]:.1f}% "
                f"of the fused risk assessment."
            )

    # ------------------------------------------------------------------
    # 2. Explain cross-modal consistency.
    # ------------------------------------------------------------------
    if consistency is not None:
        if consistency.consistency_level == "INSUFFICIENT_DATA":
            reasoning.append(
                "Cross-modal consistency: insufficient data to compare "
                "module risk scores."
            )
        else:
            reasoning.append(
                f"Cross-modal consistency: "
                f"{consistency.consistency_level.lower()} "
                f"({consistency.consistency_score:.2f}), based on "
                f"{len(consistency.available_modules)} available modules."
            )

            if (
                consistency.highest_risk_module is not None
                and consistency.lowest_risk_module is not None
            ):
                highest = _display_name(
                    ModuleName(consistency.highest_risk_module)
                )
                lowest = _display_name(
                    ModuleName(consistency.lowest_risk_module)
                )

                reasoning.append(
                    f"Risk comparison: {highest} reported the highest "
                    f"normalized module risk, while {lowest} reported "
                    f"the lowest."
                )

            if consistency.disagreement_modules:
                disagreement_names = ", ".join(
                    _display_name(ModuleName(module))
                    for module in consistency.disagreement_modules
                )
                reasoning.append(
                    f"Cross-modal disagreement detected in: "
                    f"{disagreement_names}."
                )

    # ------------------------------------------------------------------
    # 3. Identify the largest actual fusion contributor.
    # ------------------------------------------------------------------
    if factors:
        highest_contributor = max(
            factors,
            key=factors.get,
        )
        highest_percentage = factors[highest_contributor]

        try:
            highest_name = _display_name(
                ModuleName(highest_contributor)
            )
        except ValueError:
            # Defensive fallback if a future module is added without
            # updating the enum at the same time.
            highest_name = highest_contributor.replace("_", " ").title()

        reasoning.append(
            f"Primary fusion contributor: {highest_name} "
            f"({highest_percentage:.1f}% of the fused assessment)."
        )

    # ------------------------------------------------------------------
    # 4. Final assessment.
    # ------------------------------------------------------------------
    reasoning.append(
        f"Overall assessment: {overall_risk.value}."
    )

    return reasoning