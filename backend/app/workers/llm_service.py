"""LLM service wrapper with model routing and embeddings."""

import logging
import hashlib
from typing import List, Dict, Any, Tuple

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


async def generate_embedding(text: str) -> Tuple[List[float], str]:
    """Generate embedding vector for text using OpenAI API."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.openai.com/v1/embeddings",
                headers={
                    "Authorization": f"Bearer {settings.LITELLM_API_KEY or 'dummy-key'}",
                    "Content-Type": "application/json",
            },
                json={
                    "input": text,
                    "model": settings.EMBEDDING_MODEL,
                },
                timeout=30.0,
            )
            
            if response.status_code == 200:
                data = response.json()
                embedding = data["data"][0]["embedding"]
                content_hash = hashlib.sha256(text.encode()).hexdigest()[:64]
                return embedding, content_hash
            else:
                logger.error(f"Embedding API error: {response.status_code} - {response.text}")
                # Return zero vector as fallback
                return [0.0] * settings.EMBEDDING_DIMENSION, "fallback"
                
    except Exception as e:
        logger.error(f"Error generating embedding: {e}")
        return [0.0] * settings.EMBEDDING_DIMENSION, "error"


async def chat_completion(
    messages: List[Dict[str, str]],
    model: str = None,
    temperature: float = 0.7,
    max_tokens: int = 1000,
) -> str:
    """Send a chat completion request with model routing.
    
    Uses default model (GPT-4o-mini) unless overridden.
    """
    model = model or settings.DEFAULT_MODEL
    api_key = settings.LITELLM_API_KEY or "dummy-key"
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=60.0,
            )
            
            if response.status_code == 200:
                data = response.json()
                return data["choices"][0]["message"]["content"]
            else:
                logger.error(f"Chat API error: {response.status_code} - {response.text}")
                return f"[Error: API returned {response.status_code}]"
                
    except Exception as e:
        logger.error(f"Error in chat completion: {e}")
        return "[Error: Unable to generate response]"


async def detect_drift_with_llm(
    intent_description: str,
    observed_state: str,
    evidence: List[Dict[str, str]],
) -> Dict[str, Any]:
    """Use LLM to detect drift between intent and observed state.
    
    Returns: {
        "is_drift": bool,
        "confidence": float,
        "description": str,
        "severity": str,
    }
    """
    evidence_text = "\n".join([
        f"- [{e.get('type', 'unknown')}] {e.get('source', 'unknown')}: {e.get('excerpt', '')[:200]}"
        for e in evidence[:5]
    ])
    
    prompt = f"""You are a precise engineering drift detector. Analyze whether the observed state matches the stated intent.

INTENT: {intent_description}

OBSERVED STATE: {observed_state}

EVIDENCE:
{evidence_text}

Analyze carefully. Is there a meaningful drift between what was intended and what was actually done?

Respond in this exact format:
DRIFT: [yes/no]
CONFIDENCE: [0.0-1.0]
SEVERITY: [critical/high/medium/low]
DESCRIPTION: [one sentence explaining the drift, or "No drift detected"]
"""

    try:
        response = await chat_completion(
            messages=[
                {"role": "system", "content": "You are a precise drift detection system. Only report drift when there is clear evidence of misalignment. Prefer under-detection over false positives."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=300,
        )
        
        # Parse response
        result = {"is_drift": False, "confidence": 0.0, "description": "", "severity": "low"}
        
        for line in response.strip().split("\n"):
            if line.startswith("DRIFT:"):
                result["is_drift"] = "yes" in line.lower()
            elif line.startswith("CONFIDENCE:"):
                try:
                    result["confidence"] = float(line.split(":", 1)[1].strip())
                except ValueError:
                    pass
            elif line.startswith("SEVERITY:"):
                result["severity"] = line.split(":", 1)[1].strip().lower()
            elif line.startswith("DESCRIPTION:"):
                result["description"] = line.split(":", 1)[1].strip()
        
        return result
        
    except Exception as e:
        logger.error(f"Error in drift LLM detection: {e}")
        return {"is_drift": False, "confidence": 0.0, "description": f"Error: {e}", "severity": "low"}
