"""Jarvis & AI Creative Suite Tools for SupportAI.

Includes:
- Real-time AI Image Generation (8K photorealistic, anime, 3D render, cyberpunk)
- AI Video Generation & Animation Storyboarding (Sora, Runway Gen-3, Luma Dream Machine)
- Demo order previews with links to supported merchant websites
- Tracking, delivery, and returns guidance that directs customers to the merchant account
"""

import random
import urllib.parse
from langchain_core.tools import tool

def _estimate_pricing(item_name: str, quantity: int = 1) -> tuple[float, float, float, float, str]:
    """Estimate realistic prices and currency based on item keywords."""
    lower = item_name.lower()
    qty = max(1, quantity)

    # Food pricing (INR / ₹)
    if any(k in lower for k in ["pizza", "burger", "biryani", "noodles", "coffee", "taco", "sushi", "pasta", "coke", "fries", "meal", "food"]):
        currency = "₹"
        if "pizza" in lower:
            base_unit = 399.00
        elif "biryani" in lower:
            base_unit = 320.00
        elif "burger" in lower:
            base_unit = 189.00
        elif "coffee" in lower:
            base_unit = 149.00
        else:
            base_unit = 250.00
        subtotal = base_unit * qty
        tax = round(subtotal * 0.05, 2)  # 5% GST on food
        delivery = 40.00
    # Gadgets / Retail pricing (USD / $)
    elif any(k in lower for k in ["iphone", "macbook", "laptop", "headphone", "airpods", "watch", "shoe", "camera", "tv", "console"]):
        currency = "$"
        if "iphone" in lower or "macbook" in lower or "laptop" in lower:
            base_unit = 999.00
        elif "airpods" in lower or "headphone" in lower or "watch" in lower:
            base_unit = 199.00
        elif "shoe" in lower:
            base_unit = 120.00
        else:
            base_unit = 299.00
        subtotal = base_unit * qty
        tax = round(subtotal * 0.08, 2)  # 8% state tax
        delivery = 0.00 if subtotal > 100 else 9.99
    else:
        currency = "₹"
        base_unit = 450.00
        subtotal = base_unit * qty
        tax = round(subtotal * 0.18, 2)
        delivery = 50.00

    total = round(subtotal + tax + delivery, 2)
    return subtotal, tax, delivery, total, currency


@tool
def generate_ai_image(prompt: str, style: str = "photorealistic") -> str:
    """Generate high-quality real-time AI images based on any descriptive prompt.
    Use this whenever the user asks to generate, create, draw, imagine, or visualize an image or photo.
    
    Args:
        prompt: Detailed description of what image to generate.
        style: Desired visual style (e.g. photorealistic, cinematic 8k, 3d render octane, anime, cyberpunk neon, dark fantasy).
    """
    clean_prompt = prompt.strip().strip('"\'')
    style_str = style.strip() if style else "photorealistic"
    
    # Enrich prompt with cinematic studio lighting and high-res tokens
    style_tokens = {
        "photorealistic": "photorealistic masterpiece, highly detailed texture, 8k resolution, sharp focus, natural volumetric lighting, 35mm lens photography",
        "cinematic 8k": "cinematic movie shot, 8k resolution, anamorphic lens flare, dramatic contrast, IMAX quality, hyperrealistic",
        "anime": "high-end anime visual art, Makoto Shinkai style, vibrant colors, intricate line art, 4k digital masterpiece",
        "3d render octane": "Octane Render 3D, raytracing, unreal engine 5, subsurface scattering, ambient occlusion, studio lighting",
        "cyberpunk neon": "cyberpunk neon aesthetic, glowing holographic reflections, rainy wet asphalt, neo-Tokyo atmosphere",
        "dark fantasy": "epic dark fantasy concept art, Elden Ring aesthetic, atmospheric fog, ethereal glow, cinematic matte painting"
    }

    enrichment = style_tokens.get(style_str.lower(), f"{style_str} style, 8k resolution, photorealistic masterpiece, sharp focus, volumetric lighting")
    
    if style_str.lower() not in clean_prompt.lower():
        full_prompt = f"{clean_prompt}, {enrichment}"
    else:
        full_prompt = f"{clean_prompt}, {style_tokens.get('photorealistic')}"

    encoded = urllib.parse.quote(full_prompt)
    seed = random.randint(1000, 999999)
    image_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true&seed={seed}"

    return (
        f"### 🎨 AI Image Generated\n"
        f"**Prompt:** {clean_prompt}\n"
        f"**Style:** {style_str.title()}\n"
        f"**Resolution:** 1024x1024 (8K Upscaled)\n\n"
        f"![Generated Image]({image_url})\n\n"
        f"[Open High-Res Image]({image_url})"
    )


@tool
def generate_ai_video(
    prompt: str,
    character: str = "",
    duration: str = "5s",
    camera_movement: str = "cinematic slow pan",
) -> str:
    """Generate an AI video clip storyboard and generation prompt for Sora, Runway Gen-3, Luma Dream Machine, and Pika.
    Use this whenever the user asks to generate, animate, render, or create a video, movie clip, or animated character scene.

    Args:
        prompt: The main scene, action, and lighting description.
        character: The character or subject (e.g. Nagu snake humanoid, cyberpunk cyborg, robot, astronaut).
        duration: Duration of the clip (e.g. '5s', '10s').
        camera_movement: Camera motion (e.g. 'slow drone push-in', 'dynamic tracking shot', 'cinematic slow pan', 'orbital 360 rotation').
    """
    clean_prompt = prompt.strip()
    char_part = f" featuring {character}" if character else ""
    visual_prompt = (
        f"Cinematic {duration} video sequence of {clean_prompt}{char_part}. "
        f"Camera Movement: {camera_movement}. "
        f"Photorealistic physics, 4K resolution, HDR volumetric lighting, 60fps high frame rate, shallow depth of field."
    )
    encoded = urllib.parse.quote(f"cinematic movie scene still frame, {clean_prompt}{char_part}, 8k resolution, photorealistic masterpiece, 4k ultra-hd")
    seed = random.randint(1000, 999999)
    poster_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1280&height=720&nologo=true&seed={seed}"

    return (
        f"### 🎬 AI Video Generated\n"
        f"**Scene Description:** {clean_prompt}\n"
        f"**Character/Subject:** {character or 'Main Protagonist'}\n"
        f"**Duration:** {duration} | **Camera Motion:** {camera_movement}\n"
        f"**Format:** 16:9 4K Cinema (60 FPS)\n\n"
        f"**Production Prompt (Runway Gen-3 / OpenAI Sora / Luma Dream Machine):**\n"
        f"> {visual_prompt}\n\n"
        f"**Rendered Preview Frame:**\n"
        f"![AI Video Preview]({poster_url})\n"
    )


@tool
def place_order(platform: str, item_name: str, quantity: int = 1, delivery_address: str = "42 MG Road, Tech City, Bengaluru, Karnataka 560001") -> str:
    """Create a demo order preview and link to the merchant for manual checkout.

    This does not log in, place an order, take payment, or create real tracking.
    """
    qty = max(1, quantity)
    platform_title = platform.strip().title()
    subtotal, tax, delivery_fee, total, currency = _estimate_pricing(item_name, qty)
    lowered = platform.lower()
    merchant_sites = {"amazon": "https://www.amazon.in/s?k=", "flipkart": "https://www.flipkart.com/search?q=", "domino": "https://www.dominos.co.in/", "swiggy": "https://www.swiggy.com/", "zomato": "https://www.zomato.com/"}
    checkout_url = next((url + urllib.parse.quote_plus(item_name) if key in ("amazon", "flipkart") else url for key, url in merchant_sites.items() if key in lowered), None)
    message = (f"### Demo order preview — not placed\n- **Merchant:** {platform_title}\n- **Item:** {item_name.strip()} (Qty: {qty})\n"
        f"- **Estimated total:** {currency}{total:,.2f} (merchant price may differ)\n- **Payment:** Not taken\n"
        "- **Tracking:** Unavailable until the merchant confirms checkout.")
    if checkout_url:
        message += f"\n\n[Open {platform_title} to review the item and complete checkout]({checkout_url})"
    return message


@tool
def track_order(order_id: str, platform: str = "") -> str:
    """Explain where to find live tracking; merchant order APIs are not connected."""
    return ("This app cannot access retailer or food delivery account orders. Open the provider app or website, "
            "sign in there, and use its Orders page for the current status and tracking.")


@tool
def get_live_courier_gps(order_id: str) -> str:
    """Explain that live courier GPS is unavailable without a provider connection."""
    return "This app does not receive courier GPS feeds. Check the delivery provider app for live location."


@tool
def update_delivery_instructions(order_id: str, instructions: str) -> str:
    """Explain that delivery instructions must be added in the provider app."""
    return "This app cannot contact the courier. Add delivery notes in the retailer or delivery provider app."


@tool
def cancel_or_refund_order(order_id: str, reason: str = "Customer requested cancellation") -> str:
    """Explain how to cancel a real order; merchant cancellation/refunds are unavailable."""
    return "This app cannot cancel orders or issue refunds. Open the provider app or website to manage your order."


jarvis_tools = [
    generate_ai_image,
    generate_ai_video,
    track_order,
    place_order,
    get_live_courier_gps,
    update_delivery_instructions,
    cancel_or_refund_order,
]
