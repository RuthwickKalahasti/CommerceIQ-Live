from pathlib import Path
from dotenv import dotenv_values
import requests
import json
import time
import os
from src.ai.public_quota import reserve_attempt

ROOT = Path(__file__).resolve().parents[2]


class ProviderError(RuntimeError):
    pass


class GeminiProvider:

    def __init__(self):

        config = dotenv_values(ROOT / ".env.ai")

        self.key = os.getenv("GEMINI_API_KEY") or config.get("GEMINI_API_KEY")
        self.model = os.getenv("AI_MODEL") or config.get("AI_MODEL")

        if not self.key or not self.model:
            raise ProviderError("Gemini configuration missing.")

        self.model = self.model.removeprefix("models/")

        self.url = (
            "https://generativelanguage.googleapis.com"
            f"/v1beta/models/{self.model}:generateContent"
        )

    def generate_json(
        self,
        system_instruction,
        prompt,
        schema
    ):

        start = time.perf_counter()

        payload = {
            "systemInstruction": {
                "parts": [{"text": system_instruction}]
            },
            "contents": [{
                "role": "user",
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json",
                "responseSchema": schema
            }
        }

        max_attempts = 3
        retryable_statuses = {500, 502, 503, 504}

        for attempt in range(1, max_attempts + 1):

            try:

                reserve_attempt()
                response = requests.post(
                    self.url,
                    headers={
                        "x-goog-api-key": self.key,
                        "Content-Type": "application/json"
                    },
                    json=payload,
                    timeout=45,
                    allow_redirects=False
                )

            except requests.RequestException:

                raise ProviderError(
                    "Gemini network request failed."
                ) from None

            if response.status_code not in retryable_statuses:
                break

            if attempt == max_attempts:
                break

            delay = 5 * (2 ** (attempt - 1))

            print(
                f"[RETRY] Gemini HTTP {response.status_code}. "
                f"Attempt {attempt}/{max_attempts}. "
                f"Waiting {delay} seconds."
            )

            time.sleep(delay)

        if response.status_code != 200:

            raise ProviderError(
                f"Gemini HTTP error {response.status_code}."
            )

        try:

            data = response.json()

            candidates = data.get("candidates", [])

            if not candidates:
                raise ValueError("No candidates.")

            candidate = candidates[0]

            if candidate.get("finishReason") != "STOP":
                raise ValueError("Incomplete response.")

            parts = candidate.get(
                "content", {}
            ).get("parts", [])

            text = "".join(
                part.get("text", "")
                for part in parts
                if not part.get("thought", False)
            )

            output = json.loads(text)

            if not isinstance(output, dict):
                raise ValueError("Expected JSON object.")

        except (ValueError, TypeError, KeyError):

            raise ProviderError(
                "Invalid structured model response."
            ) from None

        return {
            "output": output,
            "model": self.model,
            "usage": data.get("usageMetadata", {}),
            "execution_seconds": round(
                time.perf_counter() - start, 3
            )
        }
