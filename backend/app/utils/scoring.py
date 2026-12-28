import math
from typing import Dict, Any, List, Optional


class ScoringCalculator:
    # Base penalty weights for unique deduplicated local findings (agents + static AST tools)
    SEVERITY_PENALTIES = {
        "CRITICAL": 35,
        "HIGH": 22,
        "MEDIUM": 10,
        "LOW": 3,
    }

    @staticmethod
    def _normalize_category(category: str) -> str:
        cat = (category or "").lower()
        if "sec" in cat:
            return "security"
        if "perf" in cat:
            return "performance"
        if "test" in cat or "resilien" in cat:
            return "testing"
        return "quality"

    @classmethod
    def calculate_scores(
        cls,
        security_score: int,
        quality_score: int,
        performance_score: int,
        testing_score: int,
        maintainability_score: int,
        local_findings: Optional[List[Dict[str, Any]]] = None,
        file_count: int = 1,
    ) -> Dict[str, int]:
        """
        Compute calibrated local scores (0-100).

        When `local_findings` (deduplicated local agents + Bandit/Ruff/Radon, excluding Groq AI)
        are provided:
          - Normalizes LOW/MEDIUM style & maintainability penalties across multi-file repos
            using sqrt(file_count) so large codebases do not artificially collapse to 0/100.
          - Keeps HIGH/CRITICAL security findings undiluted so severe flaws are accurately reflected.
          - Factors verified static AST findings (Bandit, Ruff, Radon) directly into local scores.
          - Applies realistic severity ceilings to the overall score when CRITICAL/HIGH
            security vulnerabilities exist.
        """
        if local_findings is not None:
            norm_divisor = max(1.0, math.sqrt(max(1, file_count)))
            cat_penalties = {"security": 0.0, "quality": 0.0, "performance": 0.0, "testing": 0.0}
            crit_sec_count = 0
            high_sec_count = 0
            crit_other_count = 0

            for f in local_findings:
                sev = (f.get("severity") or "LOW").upper()
                base_pen = cls.SEVERITY_PENALTIES.get(sev, 3)
                cat = cls._normalize_category(f.get("category", ""))

                if sev == "CRITICAL":
                    cat_penalties[cat] += base_pen
                    if cat == "security":
                        crit_sec_count += 1
                    else:
                        crit_other_count += 1
                elif sev == "HIGH":
                    # Security HIGH flaws are never diluted across files; non-security scales mildly
                    if cat == "security":
                        cat_penalties[cat] += base_pen
                        high_sec_count += 1
                    else:
                        cat_penalties[cat] += base_pen / max(1.0, norm_divisor ** 0.5)
                else:
                    # LOW/MEDIUM findings scale sublinearly with repository size
                    cat_penalties[cat] += base_pen / norm_divisor

            # Cap non-critical style/quality drain on clean-ish files slightly while keeping security sharp
            security_score = max(0, min(100, int(round(100 - cat_penalties["security"]))))
            quality_score = max(0, min(100, int(round(100 - cat_penalties["quality"]))))
            performance_score = max(0, min(100, int(round(100 - cat_penalties["performance"]))))
            testing_score = max(0, min(100, int(round(100 - cat_penalties["testing"]))))
            maintainability_score = max(0, min(100, int(round(quality_score * 0.96))))

            # Blend weighted composite: Security 30%, Quality 25%, Performance 20%, Testing 15%, Maintainability 10%
            overall = int(round(
                security_score * 0.30 +
                quality_score * 0.25 +
                performance_score * 0.20 +
                testing_score * 0.15 +
                maintainability_score * 0.10
            ))

            # Realistic severity ceilings so critical vulnerabilities never hide behind high style scores
            if crit_sec_count > 0:
                ceiling = max(12, 42 - (crit_sec_count - 1) * 10 - high_sec_count * 6)
                overall = min(overall, ceiling)
            elif high_sec_count >= 2:
                ceiling = max(25, 55 - (high_sec_count - 2) * 8)
                overall = min(overall, ceiling)
            elif high_sec_count == 1:
                overall = min(overall, 65)
            elif crit_other_count > 0:
                overall = min(overall, 55)
        else:
            # Legacy weighted composite (backward-compatible)
            overall = int(
                security_score * 0.30 +
                quality_score * 0.25 +
                performance_score * 0.20 +
                testing_score * 0.15 +
                maintainability_score * 0.10
            )

        overall = max(0, min(100, overall))

        return {
            "overall": overall,
            "code_quality": max(0, min(100, quality_score)),
            "security": max(0, min(100, security_score)),
            "performance": max(0, min(100, performance_score)),
            "testing": max(0, min(100, testing_score)),
            "maintainability": max(0, min(100, maintainability_score)),
        }