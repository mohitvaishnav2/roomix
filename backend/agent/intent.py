"""
Agent Intent Classification — determines what the user is asking for.

Uses weighted keyword + regex pattern matching with entity extraction.
No external LLM required.
"""

import re
from .schemas import Intent, IntentResult, ExtractedEntities


# ─── Entity Vocabularies ────────────────────────────────────────────

CULTURE_MAP = {
    "indian": "Indian Traditional",
    "indian traditional": "Indian Traditional",
    "japanese": "Japanese",
    "japan": "Japanese",
    "arabic": "Arabic",
    "arab": "Arabic",
    "moroccan": "Arabic",
    "mediterranean": "Mediterranean",
    "scandinavian": "Scandinavian",
    "nordic": "Scandinavian",
    "scandi": "Scandinavian",
    "african": "African",
    "western": "Western Modern",
    "western modern": "Western Modern",
    "modern": "Western Modern",
}

THEME_MAP = {
    "gen z": "Gen Z",
    "genz": "Gen Z",
    "gen-z": "Gen Z",
    "royal": "Royal",
    "opulent": "Royal",
    "luxury": "Royal",
    "luxurious": "Royal",
    "classic": "Classic",
    "traditional": "Classic",
    "timeless": "Classic",
    "minimal": "Minimal",
    "minimalist": "Minimal",
    "minimalism": "Minimal",
}

FURNITURE_KEYWORDS = [
    "sofa", "chair", "table", "desk", "bed", "shelf", "cabinet",
    "couch", "wardrobe", "lamp", "rug", "curtain", "ottoman",
    "mirror", "bookshelf", "dresser", "chandelier", "stool",
    "nightstand", "armchair", "recliner", "console", "daybed",
]

MATERIAL_KEYWORDS = [
    "wood", "metal", "leather", "fabric", "glass", "marble", "stone",
    "bamboo", "rattan", "velvet", "linen", "concrete", "brass", "copper",
    "teak", "oak", "walnut", "iron", "steel", "ceramic", "porcelain",
]

COLOR_KEYWORDS = [
    "white", "black", "brown", "grey", "gray", "beige", "cream", "ivory",
    "blue", "navy", "teal", "green", "sage", "olive", "red", "burgundy",
    "gold", "yellow", "pink", "orange", "terracotta", "cognac", "charcoal",
    "neutral", "warm", "cool", "pastel", "earthy", "dark", "light",
]

TOPIC_KEYWORDS = {
    "color": ["color", "colour", "palette", "paint", "shade", "tone", "hue", "wall color", "accent color"],
    "furniture": ["furniture", "sofa", "chair", "table", "desk", "bed", "shelf", "cabinet"],
    "lighting": ["light", "lighting", "lamp", "bright", "dark", "chandelier", "sconce", "pendant"],
    "layout": ["layout", "arrange", "placement", "space", "flow", "organize", "position", "zone"],
    "materials": ["material", "wood", "fabric", "leather", "metal", "stone", "marble", "texture"],
}


# ─── Intent Patterns ────────────────────────────────────────────────

_INTENT_RULES: dict[Intent, dict] = {
    Intent.GREETING: {
        "keywords": ["hi", "hello", "hey", "good morning", "good evening", "good afternoon", "howdy", "what's up"],
        "patterns": [r"^(hi|hello|hey|howdy)\b", r"^good (morning|evening|afternoon)"],
        "weight": 1.5,
    },
    Intent.SAVE_PREFERENCE: {
        "keywords": [
            "i prefer", "i like", "i want", "my budget", "i don't like", "i hate",
            "save my", "remember that i", "my preference", "my style is", "favorite",
        ],
        "patterns": [
            r"i (prefer|like|want|love|enjoy)\b",
            r"my (budget|preference|style|taste)\b",
            r"i (don't|do not|dont) (like|want|prefer)",
            r"remember (that|my)",
        ],
        "weight": 2.0,
    },
    Intent.RECALL_MEMORY: {
        "keywords": [
            "what did i", "what was my", "earlier", "previous", "recall",
            "my history", "what style did i", "what did you save", "my preferences",
            "what do you know about me", "what do you remember",
        ],
        "patterns": [
            r"what (did|was|were) (i|my)",
            r"(earlier|before|previous|last time)",
            r"(recall|remember) (what|my)",
            r"my (history|preference|past|profile)",
        ],
        "weight": 2.0,
    },
    Intent.EXPLAIN_RECOMMENDATION: {
        "keywords": [
            "why did you", "explain", "reason", "why suggest", "why recommend",
            "how come", "why this", "why that", "why those", "tell me why",
            "reasoning behind",
        ],
        "patterns": [
            r"why (did you|do you|was|is|are|this|that|those|the)\b",
            r"explain (the|this|why|your)",
            r"reason (for|behind)",
            r"how come",
        ],
        "weight": 1.8,
    },
    Intent.GENERATE_RECOMMENDATIONS: {
        "keywords": [
            "give me", "suggest", "recommend", "create", "generate", "design for",
            "version", "make it", "redesign", "redo", "show me", "try",
        ],
        "patterns": [
            r"give me .*(version|design|style|recommendation|look)",
            r"(suggest|recommend|create|generate|show) .*(design|furniture|style|look|palette)",
            r"make (it|this|my room) .*(look|feel|more)",
            r"(try|do|go with) .*(japanese|arabic|indian|scandinavian|african|mediterranean|western|minimal|royal|classic|gen.?z)",
        ],
        "weight": 1.5,
    },
    Intent.COMPARE_DESIGNS: {
        "keywords": ["compare", "versus", "difference", "which is better", "between"],
        "patterns": [
            r"compare",
            r"(difference|differences) between",
            r"which (is|would be) better",
            r"\bvs\.?\b",
        ],
        "weight": 2.0,
    },
    Intent.GENERATE_SCENE: {
        "keywords": [
            "create a room", "generate a room", "build a room", "make a room",
            "create room", "generate room", "build room", "make room",
            "design a room", "set up a room", "create me a",
            "make me a", "build me a", "generate me a",
            "create a 3d", "generate 3d", "3d room", "vr room",
            "create a modern", "create a japanese", "create a scandinavian",
            "create a minimal", "create a royal", "create a arabic",
            "room with", "living room with", "bedroom with", "kitchen with",
            "office with", "studio with", "dining room with",
        ],
        "patterns": [
            r"(create|generate|build|make|design)\s+(me\s+)?a\s+(\w+\s+)?(room|bedroom|living room|kitchen|office|lounge|studio|dining)",
            r"(create|generate|build|make|design)\s+(me\s+)?a\s+\w+\s+\w+\s+(room|bedroom|living|kitchen|office)",
            r"(room|bedroom|living room|kitchen|office)\s+with\s+.*(sofa|chair|table|wardrobe|bed|lamp|desk|shelf|cabinet)",
            r"(create|generate|build|make)\s+.*\broom\b.*\bwith\b",
            r"\b(3d|vr)\s+(room|scene|preview)\b",
        ],
        "weight": 2.5,
    },
    Intent.CATALOG_SEARCH: {
        "keywords": [
            "find me", "search for", "show me a", "buy", "purchase", "product",
            "catalog", "catalogue", "shop", "price", "store", "available",
            "where can i", "cost", "options for",
        ],
        "patterns": [
            r"(find|search|show|get) me .*(sofa|chair|table|lamp|rug|desk|bed|shelf|cabinet|dresser)",
            r"(buy|purchase|shop|order) .*(furniture|sofa|chair|table)",
            r"(how much|what.*cost|price of)",
            r"(options|products|items) (for|in|with)",
            r"(cognac|leather|wooden|marble|velvet|brass) .*(sofa|chair|table|lamp|shelf)",
        ],
        "weight": 2.0,
    },
    Intent.ROOM_CONTEXT_QUESTION: {
        "keywords": [
            "my room", "based on", "uploaded", "the analysis", "room type",
            "current room", "the room", "in my room", "for my room", "my space",
        ],
        "patterns": [
            r"(my|the|this) (room|space)",
            r"based on .*(upload|analysis|room|image|photo)",
            r"(what|how) .*(my|the) (room|space)",
        ],
        "weight": 1.3,
    },
    Intent.SIMPLIFY_RECOMMENDATION: {
        "keywords": [
            "simplify", "fewer", "less", "reduce", "too many", "minimize",
            "simpler", "tone down", "too much", "cheaper", "budget friendly",
        ],
        "patterns": [
            r"(simplify|reduce|fewer|less|minimize|trim)",
            r"too (many|much|expensive|complex|busy)",
            r"(simpler|cheaper|budget)",
            r"tone.*(down|it)",
        ],
        "weight": 1.8,
    },
    Intent.GENERAL_ADVICE: {
        "keywords": [
            "how can", "how do", "what should", "what are", "advice", "tips",
            "help me", "guidance", "idea", "ideas", "what color", "what furniture",
            "best way", "good for", "right for", "suitable",
        ],
        "patterns": [
            r"how (can|do|should|would)",
            r"what (should|are|is|would|color|furniture|lighting)",
            r"(any|some|give me) (advice|tips|ideas|suggestions)",
            r"(best|right|suitable|good) (way|choice|option|material|color|style) (for|to)",
        ],
        "weight": 1.3,
    },
}


# ─── Entity Extraction ──────────────────────────────────────────────

def _extract_entities(message: str) -> ExtractedEntities:
    lower = message.lower()

    # Cultures — match longer phrases first
    cultures = []
    for key in sorted(CULTURE_MAP, key=len, reverse=True):
        if key in lower:
            val = CULTURE_MAP[key]
            if val not in cultures:
                cultures.append(val)

    # Themes — match longer phrases first
    themes = []
    for key in sorted(THEME_MAP, key=len, reverse=True):
        if key in lower:
            val = THEME_MAP[key]
            if val not in themes:
                themes.append(val)

    # Furniture items mentioned
    furniture_items = [kw for kw in FURNITURE_KEYWORDS if kw in lower]

    # Materials mentioned
    materials = [kw for kw in MATERIAL_KEYWORDS if kw in lower]

    # Colors mentioned
    colors = [kw for kw in COLOR_KEYWORDS if kw in lower]

    # Topics
    topics = []
    for topic, keywords in TOPIC_KEYWORDS.items():
        if any(kw in lower for kw in keywords):
            topics.append(topic)

    # Preference phrases
    preferences: list[str] = []
    pref_patterns = [
        r"i (?:prefer|like|love|enjoy|want) (.+?)(?:\.|$|,)",
        r"i (?:don't|do not|dont) (?:like|want|prefer) (.+?)(?:\.|$|,)",
        r"my (?:budget|preference|style) (?:is|:) (.+?)(?:\.|$|,)",
    ]
    for pat in pref_patterns:
        m = re.search(pat, lower)
        if m:
            preferences.append(m.group(0).strip().rstrip("."))

    return ExtractedEntities(
        cultures=cultures,
        themes=themes,
        furniture_items=furniture_items,
        materials=materials,
        colors=colors,
        topics=topics,
        preferences=preferences,
    )


# ─── Intent Scoring ─────────────────────────────────────────────────

def _keyword_match(keyword: str, text: str) -> bool:
    """Word-boundary-aware keyword match to avoid substring false positives."""
    # Multi-word phrases can use plain `in`
    if " " in keyword:
        return keyword in text
    return bool(re.search(rf"\b{re.escape(keyword)}\b", text))


def classify_intent(message: str, history: list[dict] | None = None) -> IntentResult:
    """Score each intent and return the best match with extracted entities."""
    lower = message.lower().strip()
    entities = _extract_entities(message)

    scores: dict[Intent, float] = {intent: 0.0 for intent in Intent}

    for intent, rule in _INTENT_RULES.items():
        w = rule["weight"]
        # Keyword hits — word-boundary matching prevents substring collisions
        for kw in rule["keywords"]:
            if _keyword_match(kw, lower):
                scores[intent] += w
        # Pattern hits (stronger signal)
        for pat in rule["patterns"]:
            if re.search(pat, lower, re.IGNORECASE):
                scores[intent] += w * 1.5

    # ── Contextual boosts ──

    # Two cultures or "vs" → compare
    if len(entities.cultures) >= 2 or re.search(r"\bvs\.?\b", lower):
        scores[Intent.COMPARE_DESIGNS] += 3.0

    # Culture/theme mention + action verb → generate
    if (entities.cultures or entities.themes) and scores[Intent.GENERATE_RECOMMENDATIONS] > 0:
        scores[Intent.GENERATE_RECOMMENDATIONS] += 2.0

    # Very short greeting with no substance (only works for truly short messages)
    words = lower.split()
    if len(words) <= 3 and scores[Intent.GREETING] > 0:
        scores[Intent.GREETING] += 2.0
    # Suppress greeting if message is longer and has real content
    if len(words) > 5 and scores[Intent.GREETING] > 0:
        non_greeting_max = max(
            (s for i, s in scores.items() if i != Intent.GREETING), default=0
        )
        if non_greeting_max > 0:
            scores[Intent.GREETING] *= 0.3

    # Single culture+theme mentioned without other strong signals → generate
    if (entities.cultures and entities.themes
            and max(scores.values()) < 2.0):
        scores[Intent.GENERATE_RECOMMENDATIONS] += 2.5

    # Furniture items + material/color modifiers with search verbs → catalog search
    if entities.furniture_items and (entities.materials or entities.colors):
        scores[Intent.CATALOG_SEARCH] += 2.0

    # Explicit product/buy language → catalog search
    if any(_keyword_match(w, lower) for w in ("buy", "purchase", "price", "cost", "shop", "store", "product")):
        scores[Intent.CATALOG_SEARCH] += 1.5

    # History-aware: if last message was generate_recommendations, boost explain/simplify
    if history and len(history) >= 2:
        last_assistant = next(
            (h for h in reversed(history) if h.get("role") == "assistant"), None
        )
        if last_assistant:
            last_content = last_assistant.get("content", "").lower()
            if "recommendation" in last_content or "furniture" in last_content:
                scores[Intent.EXPLAIN_RECOMMENDATION] += 0.8
                scores[Intent.SIMPLIFY_RECOMMENDATION] += 0.5

    # Pick winner
    best_intent = max(scores, key=scores.get)
    best_score = scores[best_intent]

    total = sum(scores.values()) or 1.0
    confidence = min(best_score / total, 1.0) if best_score > 0 else 0.0

    # Minimum threshold → fall back to general advice
    if best_score < 0.5:
        best_intent = Intent.GENERAL_ADVICE
        confidence = 0.3

    return IntentResult(
        intent=best_intent,
        confidence=round(confidence, 3),
        entities=entities,
    )
