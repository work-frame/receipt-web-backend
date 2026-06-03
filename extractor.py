import json
import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

SYSTEM_PROMPT = """
You are a receipt data extraction assistant.
Your job is to read raw text from a receipt and extract key information.
You must always respond with a valid JSON object and nothing else.
No explanations, no markdown, no code blocks. Just the raw JSON.
If a field cannot be found, use the value "unknown".
"""

EXTRACTION_PROMPT = """
Extract the following fields from this receipt text and return as JSON:

- vendor_name
- receipt_number
- date (format: YYYY-MM-DD)
- items (array of objects with "description" and "amount")
- subtotal
- tax
- total_amount
- currency (e.g. NGN, USD)
- payment_method

Receipt text:
{receipt_text}
"""

def extract_receipt_data(receipt_text):
    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": EXTRACTION_PROMPT.format(receipt_text=receipt_text)}
            ],
            max_tokens=1024,
            temperature=0
        )

        raw_response = response.choices[0].message.content
        data = json.loads(raw_response)
        return data

    except json.JSONDecodeError:
        print("Model returned something that wasn't valid JSON")
        return None

    except Exception as e:
        print(f"Extraction failed: {e}")
        return None


def extract_from_image(image_base64, media_type):
    """Send an image directly to Groq vision model for extraction."""
    try:
        response = client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{media_type};base64,{image_base64}"
                            }
                        },
                        {
                            "type": "text",
                            "text": EXTRACTION_PROMPT.format(
                                receipt_text="[Extract from the image above]"
                            )
                        }
                    ]
                }
            ],
            max_tokens=1024,
            temperature=0
        )

        raw_response = response.choices[0].message.content
        data = json.loads(raw_response)
        return data

    except json.JSONDecodeError:
        print("Vision model returned invalid JSON")
        return None

    except Exception as e:
        print(f"Image extraction failed: {e}")
        return None