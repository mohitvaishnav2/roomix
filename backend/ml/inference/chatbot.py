"""
Chatbot Inference — honest hybrid approach.

HONEST ASSESSMENT:
- chatbot-data.csv is Vietnamese general chat (~7400 rows). NOT usable for
  English interior design — IGNORE completely.
- Conversation.csv is generic English small talk (~3725 rows). NOT interior
  design specific — IGNORE for training, but usable structure reference.
- No interior-design-specific conversational dataset exists in this repo.

STRATEGY:
1. PRIMARY: Template-based interior design chatbot with rich hand-written
   knowledge per culture/theme (strongest approach given zero design chat data).
2. SECONDARY: If transformers library is available, load DialoGPT-small as a
   conversational backbone for open-ended follow-ups, appending design context.
3. FUTURE: Fine-tune DialoGPT or a small LM on manually curated design Q&A
   pairs (requires ~500-1000 high-quality pairs not currently in the dataset).

The template KB below covers the most common interior design question categories.
"""
import random
from pathlib import Path

# ─── Interior Design Knowledge Templates ────────────────────────────

_TOPIC_KB = {
    "color": {
        "keywords": ["color", "colour", "palette", "paint", "shade", "tone", "hue", "wall color", "accent"],
        "responses": [
            "The 60-30-10 rule is foundational: 60% dominant colour (walls), 30% secondary (upholstery), 10% accent (decor). What room type and culture are you designing?",
            "Warm earth tones (terracotta, olive, cream) create welcoming spaces. Cool tones (slate blue, sage) work best for bedrooms aiming at calm. Your culture choice shapes which palette family to prioritise.",
            "Contrast drives sophistication — pair light walls with saturated furniture. A navy sofa against warm white walls creates instant depth.",
            "When mixing cultures, anchor around a neutral base palette and let the culture's signature colour appear in textiles and accent pieces rather than walls.",
        ],
    },
    "furniture": {
        "keywords": ["furniture", "sofa", "chair", "table", "desk", "bed", "shelf", "cabinet", "couch", "wardrobe", "storage"],
        "responses": [
            "Always consider traffic flow first — leave 90cm minimum between pieces. Then select furniture that aligns with your chosen culture's material palette (e.g., teak for Indian, bamboo for Japanese).",
            "Mix material textures within a single room for visual interest: wood + metal + fabric. Your theme (Gen Z vs Royal vs Minimal) determines how bold those contrasts should be.",
            "For small rooms, prioritise multi-functional furniture: storage ottomans, extendable tables, modular sofas. This applies across every culture — space efficiency is universal.",
            "Quality over quantity — a single statement piece (a hand-carved stool, a designer pendant chair) has more impact than five generic items.",
        ],
    },
    "lighting": {
        "keywords": ["light", "lighting", "lamp", "bright", "dark", "bulb", "chandelier", "sconce", "pendant", "led"],
        "responses": [
            "Layer three types: ambient (overhead / ceiling), task (desk / reading), and accent (wall sconces, LED strips). This creates both function and mood flexibility.",
            "Warm white (2700-3000K) for living and sleeping spaces; cooler (4000K+) for kitchens and workspaces. Your culture may influence fixture style but the Kelvin principle is universal.",
            "Natural light is your best ally. Use sheer curtains to diffuse harsh sunlight while maintaining brightness. Mirrors opposite windows double the effect.",
            "Each RoomIX culture has a signature fixture style: brass lanterns (Indian/Arabic), paper lanterns (Japanese), wrought-iron pendants (Mediterranean), minimal sconces (Scandinavian). Choose accordingly.",
        ],
    },
    "layout": {
        "keywords": ["layout", "arrange", "placement", "space", "flow", "organize", "position", "zone", "area"],
        "responses": [
            "Create distinct zones with rugs and lighting — a conversation area, a reading nook, a dining zone. The rug should be large enough for all front furniture legs.",
            "Every room needs one focal point: a fireplace, a feature wall, a statement piece. Arrange your layout so the eye is naturally drawn there.",
            "Negative space is design too — a room that feels over-full always feels smaller. Leave breathing room, especially for Minimal and Japanese aesthetics.",
            "The 'triangle' principle: position your three most-used items (e.g., sofa-table-lamp or sink-stove-fridge) in a triangle for efficient movement.",
        ],
    },
    "culture": {
        "keywords": ["culture", "indian", "japanese", "arabic", "mediterranean", "scandinavian", "african", "western"],
        "responses": [
            "Each culture brings a distinct material and pattern language. Indian Traditional emphasises carved wood and paisley textiles. Japanese centres on bamboo, rice paper, and negative space. Arabic celebrates geometric tilework (zellige) and pierced metalwork.",
            "Mediterranean design leverages indoor-outdoor flow with terracotta, whitewashed walls, and wrought iron. Scandinavian prioritises light wood, hygge textures, and maximum natural light.",
            "African design draws on bold geometric patterns (kuba cloth, kente), warm earth tones, and hand-carved elements. Western Modern is about clean lines, polished materials, and curated asymmetry.",
            "You can blend two cultures — the trick is picking a primary (80%) and a secondary accent (20%). For example, a Scandinavian base with Japanese accent creates a beautifully calm space.",
        ],
    },
    "theme": {
        "keywords": ["theme", "gen z", "royal", "classic", "minimal", "minimalist", "opulent", "vintage", "modern"],
        "responses": [
            "Gen Z aesthetic: playful, sustainable, and eclectic — mix vintage finds with modern pieces, add personal expression through art, and prioritise eco-friendly materials.",
            "Royal theme: layered opulence — velvet upholstery, gilded frames, crystal fixtures, and deep jewel tones. Every surface tells a story of craftsmanship.",
            "Classic theme: symmetry, balance, timeless quality. Think pediment mouldings, balanced arrangements, neutral-warm palettes, and investment pieces that last decades.",
            "Minimal theme: ruthless editing — every object must earn its place. Hidden storage, monochrome palettes, and sculptural negative space. Less truly is more.",
        ],
    },
}

_GENERAL_RESPONSES = [
    "I'd love to help with your space! Tell me about the room type, your preferred culture, and theme — I'll tailor my suggestions specifically.",
    "Interior design is really about aligning your space with how you live. What's the primary function of the room you're working on?",
    "Every well-designed room has three layers: function (what works), aesthetics (what looks right), and personality (what feels like you). Where would you like to start?",
    "Consider starting with a mood board — collect images that inspire you and we'll identify the common threads that define your direction.",
]


def _detect_topic(message: str) -> str | None:
    lower = message.lower()
    scores = {}
    for topic, info in _TOPIC_KB.items():
        scores[topic] = sum(1 for kw in info["keywords"] if kw in lower)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


# ─── Optional DialoGPT backbone ─────────────────────────────────────
_gpt_model = None
_gpt_tokenizer = None
_gpt_attempted = False


def _try_load_dialogpt():
    global _gpt_model, _gpt_tokenizer, _gpt_attempted
    if _gpt_attempted:
        return
    _gpt_attempted = True
    try:
        from transformers import AutoModelForCausalLM, AutoTokenizer
        import torch
        name = "microsoft/DialoGPT-small"
        print(f"  Loading chatbot backbone: {name} ...")
        _gpt_tokenizer = AutoTokenizer.from_pretrained(name, padding_side="left")
        _gpt_model = AutoModelForCausalLM.from_pretrained(name)
        _gpt_model.eval()
        print(f"  ✓ DialoGPT loaded")
    except Exception as e:
        print(f"  ⚠ DialoGPT unavailable ({e}) — template-only mode")


def _generate_with_gpt(message: str, history: list[dict]) -> str | None:
    if _gpt_model is None or _gpt_tokenizer is None:
        return None
    import torch
    ctx = ""
    for m in history[-4:]:
        if m.get("role") == "user":
            ctx += m["content"] + _gpt_tokenizer.eos_token
    ctx += message + _gpt_tokenizer.eos_token
    ids = _gpt_tokenizer.encode(ctx, return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        out = _gpt_model.generate(ids, max_new_tokens=100, pad_token_id=_gpt_tokenizer.eos_token_id,
                                   do_sample=True, top_p=0.9, top_k=50, temperature=0.8)
    resp = _gpt_tokenizer.decode(out[0][ids.shape[-1]:], skip_special_tokens=True).strip()
    return resp if len(resp) >= 10 else None


# ─── Public API ──────────────────────────────────────────────────────

def generate_response(message: str, history: list[dict]) -> str:
    """Generate a chatbot response (template-first, GPT-augmented)."""
    _try_load_dialogpt()

    topic = _detect_topic(message)

    # Template response
    if topic:
        template_resp = random.choice(_TOPIC_KB[topic]["responses"])
    else:
        template_resp = random.choice(_GENERAL_RESPONSES)

    # Try GPT augmentation for more natural feel
    gpt_resp = _generate_with_gpt(message, history)
    if gpt_resp and topic:
        return f"{gpt_resp} {template_resp}"
    return template_resp
