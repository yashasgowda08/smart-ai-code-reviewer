import os
import json
import logging
import httpx
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
FALLBACK_GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
]


def _clamp_score(value: Any, default: int) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return default


class AIService:
    @staticmethod
    def get_api_key() -> Optional[str]:
        key = os.getenv("GROQ_API_KEY", "").strip()
        return key if key and key != "your_groq_api_key_here" else None

    @classmethod
    def get_candidate_models(cls) -> List[str]:
        configured = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip()
        candidates = []
        for m in [configured, *FALLBACK_GROQ_MODELS]:
            if m and m not in candidates:
                candidates.append(m)
        return candidates

    @classmethod
    def review_code_with_groq(cls, files: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        api_key = cls.get_api_key()
        if not api_key:
            logger.info("GROQ_API_KEY not configured or empty. Using local multi-agent fallback.")
            return None

        candidate_models = cls.get_candidate_models()
        
        # Prepare code representation (first 4000 characters to stay within token limits)
        code_snippets = []
        for f in files[:5]: # Max 5 files for prompt
            fname = f.get("filename", "code.txt")
            lang = f.get("language", "Generic")
            snippet = f.get("code", "")[:3000]
            code_snippets.append(f"--- File: {fname} ({lang}) ---\n{snippet}")
            
        combined_code = "\n\n".join(code_snippets)

        system_prompt = """You are an elite Senior Principal Software Architect and Security Auditor performing an automated code review.
Analyze the provided code and return ONLY a valid JSON object matching this exact schema:
{
    "quality_score": <int 0-100>,
    "security_score": <int 0-100>,
    "performance_score": <int 0-100>,
    "maintainability_score": <int 0-100>,
    "testing_score": <int 0-100>,
    "risk_level": "<LOW|MEDIUM|HIGH|CRITICAL>",
    "risk_score": <int 0-100>,
    "findings": [
        {
            "category": "<Security|Quality|Performance|Testing>",
            "severity": "<CRITICAL|HIGH|MEDIUM|LOW>",
            "file": "<filename>",
            "line": <int>,
            "description": "<brief description>",
            "recommendation": "<actionable fix>"
        }
    ],
    "recommendations": ["<recommendation 1>", "<recommendation 2>"],
    "tests": ["<suggested test 1>", "<suggested test 2>"],
    "improved_code": "<complete, fully refactored, hardened, production-ready version of the code that fixes all bugs, security vulnerabilities, performance bottlenecks, and follows clean code best practices>",
    "code_improvements": [
        "<concrete explanation of improvement 1, e.g. added type annotations and docstrings>",
        "<concrete explanation of improvement 2, e.g. replaced unsafe eval/os.system with safe idioms>",
        "<concrete explanation of improvement 3, e.g. optimized nested loop from O(N^2) to O(N)>"
    ],
    "summary": "<2-3 sentence executive review summary>"
}
Ensure improved_code is complete and runnable. Do not include markdown code block backticks inside the JSON string; return pure JSON."""

        user_prompt = f"Review the following source code files:\n\n{combined_code}"

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        for model in candidate_models:
            try:
                payload = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"}
                }

                with httpx.Client(timeout=35.0) as client:
                    response = client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers=headers,
                        json=payload
                    )

                if response.status_code == 401:
                    logger.warning(f"Groq API authentication failed (401): {response.text[:200]}")
                    return None

                if response.status_code != 200:
                    logger.warning(
                        f"Groq model '{model}' returned status {response.status_code}: {response.text[:200]}. Trying fallback if available."
                    )
                    continue

                result_data = response.json()
                content = result_data["choices"][0]["message"]["content"]

                # Parse JSON
                cleaned = content.strip()
                if cleaned.startswith("```json"):
                    cleaned = cleaned[7:]
                if cleaned.startswith("```"):
                    cleaned = cleaned[3:]
                if cleaned.endswith("```"):
                    cleaned = cleaned[:-3]
                cleaned = cleaned.strip()

                parsed = json.loads(cleaned)

                # Validate / normalize keys
                q_score = _clamp_score(parsed.get("quality_score"), 85)
                s_score = _clamp_score(parsed.get("security_score"), 90)
                p_score = _clamp_score(parsed.get("performance_score"), 85)
                m_score = _clamp_score(parsed.get("maintainability_score"), 85)
                t_score = _clamp_score(parsed.get("testing_score"), 80)

                overall = _clamp_score(
                    round(s_score * 0.30 + q_score * 0.25 + p_score * 0.20 + t_score * 0.15 + m_score * 0.10),
                    85
                )
                risk = _clamp_score(parsed.get("risk_score"), max(0, 100 - overall))

                return {
                    "model_used": model,
                    "overall_score": overall,
                    "quality_score": q_score,
                    "security_score": s_score,
                    "performance_score": p_score,
                    "maintainability_score": m_score,
                    "testing_score": t_score,
                    "risk_score": risk,
                    "risk_level": parsed.get("risk_level", "LOW"),
                    "findings": parsed.get("findings", []),
                    "recommendations": parsed.get("recommendations", []),
                    "tests": parsed.get("tests", []),
                    "improved_code": (parsed.get("improved_code") or "").strip() or None,
                    "code_improvements": parsed.get("code_improvements", []) or [],
                    "summary": parsed.get("summary", "External AI review completed successfully.")
                }

            except Exception as e:
                logger.warning(f"Failed to communicate with Groq AI using model '{model}': {str(e)}")
                continue

        return None